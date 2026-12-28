//! noirci : pseudonymisation locale, pensee pour un agent en ligne de
//! commande comme Claude Code.
//!
//! Le besoin : tout ce qu'un agent envoie a un fournisseur de modele passe
//! par le reseau. Un binaire unique, sans runtime a installer et qui demarre
//! en quelques millisecondes, peut s'intercaler dans ce flux sans le
//! ralentir.
//!
//! La detection est celle de la reference Python (« noirci »), portee telle
//! quelle : motifs et sommes de controle, communes, vocabulaire local,
//! modele et propagation.
//!
//! Le modele ONNX ajoute les noms de personnes et de societes ecrits en
//! clair, que rien de deterministe ne peut voir. Il est OPTIONNEL : sans
//! lui le binaire fonctionne, en le disant. On ne fait pas dependre la
//! protection des secrets de la presence d'un fichier de 186 Mo.

mod checksums;
mod communes;
mod detect;
mod mcp;
mod ner;
mod outils;
mod pipeline;
mod precision;
mod prive;
mod propagation;
mod regles;
mod table;
mod texte;
mod vocabulaire;

use pipeline::Pipeline;
use std::io::{self, Read, Write};
use std::path::Path;
use table::Table;
use vocabulaire::Vocabulaire;

const AIDE: &str = r#"noirci, pseudonymisation locale de textes francais

USAGE
  noirci mask   [--table FICHIER] [--json] [--sans-modele]  < entree
  noirci unmask  --table FICHIER                            < entree
  noirci detect [--json] [--sans-modele]                    < entree
  noirci serve  [--sans-modele]
  noirci mcp    [--racine DOSSIER]... [--tables DOSSIER] [--sans-modele]
  noirci --version

  Toutes les commandes de detection acceptent --vocabulaire FICHIER : les
  noms propres a votre activite, un par ligne, « valeur = TYPE » (COMPANY
  par defaut).

COMMANDES
  mask     remplace les donnees personnelles par des jetons. La table de
           correspondance va dans --table (fichier lisible par vous seul),
           ou sur la sortie d'erreur si --table est absent.
  unmask   remet les vraies valeurs, en tolerant que le modele ait mis les
           jetons en gras ou change leur casse.
  detect   liste les entites sans rien modifier. Les positions sont comptees
           en caracteres (points de code).
  serve    mode resident : une requete JSON par ligne sur l'entree, une
           reponse JSON par ligne sur la sortie. Le modele reste charge, ce
           qui fait tomber le cout par appel de ~700 ms a ~40 ms. C'est le
           mode a utiliser quand un agent appelle en boucle.

           {"action":"mask","texte":"..."}
           {"action":"detect","texte":"..."}
           {"action":"unmask","texte":"...","jetons":{"PERSON_1":"..."}}
  mcp      serveur MCP (stdio) pour un agent : il anonymise et restaure des
           FICHIERS par leur chemin, le texte en clair n'entre jamais dans la
           conversation. Lit seulement sous --racine (par defaut le dossier
           courant). Refuse de travailler sans le modele.

EXEMPLE AVEC UN AGENT
  noirci mask --table /tmp/t.json < question.txt | mon-agent | \
    noirci unmask --table /tmp/t.json

MODELE
  Les noms de personnes et de societes demandent le modele ONNX. Il est
  cherche dans NOIRCI_MODELE, puis dans le dossier modele/ a cote du binaire
  et dans ~/.local/share/noirci/modele. Absent, le binaire fonctionne quand meme et le signale : les
  cles, identifiants et coordonnees restent masques.

Rien ne sort de la machine. Aucun appel reseau, aucune telemetrie.
"#;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let code = match executer(&args) {
        Ok(()) => 0,
        Err(message) => {
            eprintln!("noirci : {message}");
            1
        }
    };
    std::process::exit(code);
}

fn executer(args: &[String]) -> Result<(), String> {
    let commande = args.first().map(String::as_str).unwrap_or("--aide");
    let option = |nom: &str| -> Option<String> {
        args.iter()
            .position(|a| a == nom)
            .and_then(|i| args.get(i + 1))
            .cloned()
    };
    let drapeau = |nom: &str| args.iter().any(|a| a == nom);

    match commande {
        "--version" | "-v" => {
            println!("noirci {}", env!("CARGO_PKG_VERSION"));
            Ok(())
        }
        "--aide" | "-h" | "--help" | "aide" => {
            print!("{AIDE}");
            Ok(())
        }
        "detect" => {
            let texte = lire_entree()?;
            let mut pipeline = preparer(drapeau("--sans-modele"), option("--vocabulaire"))?;
            let spans = Pipeline::en_points(&texte, pipeline.detecter(&texte)?);
            if drapeau("--json") {
                afficher_json(&spans)?;
            } else {
                for s in &spans {
                    println!("{:<8} {:>6}..{:<6} {}", s.type_, s.debut, s.fin, s.valeur);
                }
                eprintln!("{} entites", spans.len());
            }
            Ok(())
        }
        "mask" => {
            let texte = lire_entree()?;
            let mut pipeline = preparer(drapeau("--sans-modele"), option("--vocabulaire"))?;
            let spans = pipeline.detecter(&texte)?;
            let resultat = table::masquer(&texte, &spans, Table::new());
            let serialisee = serde_json::to_string_pretty(&resultat.table)
                .map_err(|e| format!("serialisation de la table : {e}"))?;

            match option("--table") {
                Some(chemin) => prive::ecrire(Path::new(&chemin), serialisee.as_bytes())
                    .map_err(|e| format!("ecriture de {chemin} : {e}"))?,
                // sans fichier, la table part sur la sortie d'erreur : le
                // texte masque reste seul sur la sortie standard, donc
                // chainable dans un tube sans precaution
                None => eprintln!("{serialisee}"),
            }

            if drapeau("--json") {
                afficher_json(&serde_json::json!({
                    "texte": resultat.texte,
                    "entites": resultat.table.jetons.len(),
                }))?;
            } else {
                print!("{}", resultat.texte);
                io::stdout().flush().ok();
            }
            Ok(())
        }
        "unmask" => {
            let chemin = option("--table")
                .ok_or("unmask a besoin de --table, sinon il n'y a rien a restaurer")?;
            let brut = std::fs::read_to_string(&chemin)
                .map_err(|e| format!("lecture de {chemin} : {e}"))?;
            let table: Table = serde_json::from_str(&brut)
                .map_err(|e| format!("table illisible ({chemin}) : {e}"))?;

            let texte = lire_entree()?;
            let rapport = table::restaurer(&texte, &table);

            if drapeau("--json") {
                afficher_json(&rapport)?;
            } else {
                print!("{}", rapport.texte);
                io::stdout().flush().ok();
                if !rapport.jetons_inconnus.is_empty() {
                    eprintln!(
                        "attention : {} jeton(s) absent(s) de la table, laisses tels quels : {}",
                        rapport.jetons_inconnus.len(),
                        rapport.jetons_inconnus.join(", ")
                    );
                }
            }
            Ok(())
        }
        "serve" => servir(preparer(drapeau("--sans-modele"), option("--vocabulaire"))?),
        "mcp" => {
            let racines = args
                .windows(2)
                .filter(|w| w[0] == "--racine")
                .map(|w| w[1].clone().into())
                .collect();
            let sans_modele = drapeau("--sans-modele");
            let pipeline = preparer(sans_modele, option("--vocabulaire"))?;
            mcp::servir(pipeline, sans_modele, racines, option("--tables").map(Into::into))
        }
        autre => Err(format!("commande inconnue « {autre} ». Voir noirci --aide")),
    }
}

/// Ou trouver le modele, par ordre de priorite. On ne telecharge rien et on
/// ne devine rien d'autre : si aucun de ces emplacements ne convient, le
/// binaire fonctionne sans, et il le dit.
///
/// Le deuxieme cas est celui qui compte pour un utilisateur : il decompresse
/// l'archive, le dossier `modele/` est a cote du binaire, ca marche. Aucune
/// variable d'environnement a regler.
fn chemin_modele() -> Option<std::path::PathBuf> {
    let valide = |p: std::path::PathBuf| p.join("model_int8.onnx").exists().then_some(p);

    if let Ok(chemin) = std::env::var("NOIRCI_MODELE") {
        return valide(std::path::PathBuf::from(chemin));
    }
    let binaire = std::env::current_exe().ok()?;
    let dossier = binaire.parent()?;
    // archive distribuee : ./noirci + ./modele/
    if let Some(p) = valide(dossier.join("modele")) {
        return Some(p);
    }
    // installe dans ~/.local/bin : modele dans ~/.local/share/noirci
    if let Some(maison) = std::env::var_os("HOME") {
        let p = std::path::PathBuf::from(maison).join(".local/share/noirci/modele");
        if let Some(p) = valide(p) {
            return Some(p);
        }
    }
    // arborescence de developpement
    let nom = std::env::var("NOIRCI_MODELE_NOM")
        .unwrap_or_else(|_| regles::regles().dossier_modele.clone());
    valide(dossier.join("../../models").join(nom))
}

/// Le pipeline d'une commande. Modele absent ou illisible : on le dit, et le
/// reste du pipeline tourne entier.
fn preparer(sans_modele: bool, vocabulaire: Option<String>) -> Result<Pipeline, String> {
    let mut pipeline = Pipeline {
        vocabulaire: match vocabulaire {
            Some(chemin) => Vocabulaire::charger(Path::new(&chemin))?,
            None => Vocabulaire::default(),
        },
        ..Pipeline::default()
    };
    if sans_modele {
        return Ok(pipeline);
    }
    match chemin_modele() {
        Some(dossier) => match ner::Ner::charger(&dossier) {
            Ok(m) => pipeline.ner = Some(m),
            Err(e) => eprintln!("noirci : modele inutilisable ({e}), on continue sans lui."),
        },
        None => eprintln!(
            "noirci : modele absent, seules les couches deterministes sont actives.\n\
             Les noms de personnes et de societes ne seront PAS masques.\n\
             Indiquez le dossier du modele dans NOIRCI_MODELE pour les activer."
        ),
    }
    Ok(pipeline)
}

/// Mode resident. Le cout d'un appel avec modele est domine par le
/// chargement ; en le gardant en memoire on retombe au cout reel de
/// l'inference. Protocole volontairement bete : une ligne JSON en entree, une
/// ligne JSON en sortie, pas de negociation.
fn servir(mut pipeline: Pipeline) -> Result<(), String> {
    eprintln!("noirci : pret");

    let entree = io::stdin();
    let mut sortie = io::stdout();
    for ligne in entree.lines() {
        let ligne = ligne.map_err(|e| format!("lecture : {e}"))?;
        if ligne.trim().is_empty() {
            continue;
        }
        let reponse = traiter_ligne(&ligne, &mut pipeline);
        let rendu = serde_json::to_string(&reponse).unwrap_or_else(
            |e| format!(r#"{{"erreur":"serialisation : {e}"}}"#),
        );
        writeln!(sortie, "{rendu}").map_err(|e| format!("ecriture : {e}"))?;
        sortie.flush().ok();
    }
    Ok(())
}

fn traiter_ligne(ligne: &str, pipeline: &mut Pipeline) -> serde_json::Value {
    let requete: serde_json::Value = match serde_json::from_str(ligne) {
        Ok(v) => v,
        Err(e) => return serde_json::json!({ "erreur": format!("JSON invalide : {e}") }),
    };
    let texte = requete["texte"].as_str().unwrap_or("");
    if texte.is_empty() {
        return serde_json::json!({ "erreur": "champ texte manquant ou vide" });
    }

    let action = requete["action"].as_str().unwrap_or("mask");
    match action {
        "mask" | "detect" => {
            let spans = match pipeline.detecter(texte) {
                Ok(s) => s,
                Err(e) => return serde_json::json!({ "erreur": e }),
            };
            let mut reponse = if action == "detect" {
                serde_json::json!({ "entites": Pipeline::en_points(texte, spans) })
            } else {
                let r = table::masquer(texte, &spans, Table::new());
                serde_json::json!({ "texte": r.texte, "jetons": r.table.jetons })
            };
            // l'appelant doit savoir que les noms n'ont pas ete cherches
            reponse["modele"] =
                (pipeline.ner.is_some() && pipeline.echec_modele.is_none()).into();
            reponse
        }
        "unmask" => {
            let jetons: std::collections::BTreeMap<String, String> =
                serde_json::from_value(requete["jetons"].clone()).unwrap_or_default();
            let mut t = Table::new();
            t.jetons = jetons;
            let r = table::restaurer(texte, &t);
            serde_json::json!({
                "texte": r.texte,
                "restaures": r.restaures,
                "jetons_inconnus": r.jetons_inconnus,
            })
        }
        autre => serde_json::json!({ "erreur": format!("action inconnue : {autre}") }),
    }
}

fn lire_entree() -> Result<String, String> {
    let mut texte = String::new();
    io::stdin()
        .read_to_string(&mut texte)
        .map_err(|e| format!("lecture de l'entree : {e}"))?;
    if texte.trim().is_empty() {
        return Err("entree vide".into());
    }
    Ok(texte)
}

fn afficher_json<T: serde::Serialize>(valeur: &T) -> Result<(), String> {
    let rendu = serde_json::to_string_pretty(valeur).map_err(|e| format!("serialisation : {e}"))?;
    println!("{rendu}");
    Ok(())
}

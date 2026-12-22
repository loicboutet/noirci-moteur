//! Serveur MCP sur l'entree et la sortie standard : JSON-RPC 2.0, un message
//! par ligne.
//!
//! Les deux outils ne prennent que des CHEMINS de fichier, jamais de texte,
//! et c'est le point essentiel (doc/memory/integration_claude.md, section A).
//! Un outil « anonymiser(texte) » arrive trop tard : pour l'appeler, le modele
//! a deja le texte en clair dans son contexte, donc deja envoye. De meme, une
//! restauration qui renverrait le texte ferait repartir les vraies valeurs a
//! la requete suivante. Ici le clair est lu et ecrit sur le disque, et seuls
//! le texte masque et des comptes reviennent dans la conversation.
//!
//! Le serveur est une porte, pas un mur : il faut en plus interdire a l'agent
//! de lire les dossiers proteges autrement (voir cli/README.md).

use crate::pipeline::Pipeline;
use crate::table::{self, Table};
use crate::prive;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
use std::path::{Path, PathBuf};

const PROTOCOLE: &str = "2025-06-18";
const TAILLE_MAX: u64 = 2 * 1024 * 1024;

struct Serveur {
    pipeline: Pipeline,
    sans_modele: bool,
    /// dossiers hors desquels on ne lit ni n'ecrit
    racines: Vec<PathBuf>,
    tables: PathBuf,
}

fn dossier_tables() -> Result<PathBuf, String> {
    if let Some(d) = std::env::var_os("NOIRCI_TABLES") {
        return Ok(d.into());
    }
    let maison = std::env::var_os("HOME")
        .or_else(|| std::env::var_os("USERPROFILE"))
        .ok_or("dossier personnel introuvable, indiquez --tables")?;
    Ok(PathBuf::from(maison).join(".local/share/noirci/tables"))
}

pub fn servir(
    pipeline: Pipeline,
    sans_modele: bool,
    racines: Vec<PathBuf>,
    tables: Option<PathBuf>,
) -> Result<(), String> {
    let tables = match tables {
        Some(t) => t,
        None => dossier_tables()?,
    };
    let mut fabrique = std::fs::DirBuilder::new();
    fabrique.recursive(true);
    #[cfg(unix)]
    std::os::unix::fs::DirBuilderExt::mode(&mut fabrique, 0o700);
    fabrique
        .create(&tables)
        .map_err(|e| format!("dossier des tables {} : {e}", tables.display()))?;

    let racines = if racines.is_empty() {
        vec![std::env::current_dir().map_err(|e| e.to_string())?]
    } else {
        racines
    };
    let racines = racines
        .iter()
        .map(|r| r.canonicalize().map_err(|e| format!("racine {} : {e}", r.display())))
        .collect::<Result<_, _>>()?;
    let tables = tables.canonicalize().map_err(|e| e.to_string())?;
    let mut serveur = Serveur { pipeline, sans_modele, racines, tables };

    let mut sortie = io::stdout();
    for ligne in io::stdin().lock().lines() {
        let ligne = ligne.map_err(|e| format!("lecture : {e}"))?;
        if ligne.trim().is_empty() {
            continue;
        }
        let Some(reponse) = serveur.traiter(&ligne) else { continue };
        writeln!(sortie, "{reponse}").map_err(|e| format!("ecriture : {e}"))?;
        sortie.flush().ok();
    }
    Ok(())
}

fn erreur(id: Value, code: i32, message: &str) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "error": { "code": code, "message": message } })
}

fn outils() -> Value {
    let dossier = json!({
        "type": "string",
        "description": "Nom du dossier (affaire, client). Les fichiers d'un meme \
                        dossier partagent les jetons. « defaut » si absent."
    });
    json!([
        {
            "name": "anonymiser_fichier",
            "description": "Lit un fichier texte sur le disque et renvoie son contenu \
                pseudonymise (PERSON_1, IBAN_2...). Utiliser cet outil AU LIEU de lire \
                un fichier qui contient des donnees personnelles. La table de \
                correspondance reste sur le poste.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "chemin": { "type": "string", "description": "Fichier texte (UTF-8) a lire." },
                    "dossier": dossier
                },
                "required": ["chemin"],
                "additionalProperties": false
            }
        },
        {
            "name": "restaurer_vers_fichier",
            "description": "Lit un fichier contenant des jetons, remet les vraies valeurs \
                et ecrit le resultat dans un NOUVEAU fichier. Le contenu restaure n'est \
                jamais renvoye : ne pas relire le fichier produit, l'utilisateur l'ouvre.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "chemin_jetonise": { "type": "string", "description": "Fichier avec jetons." },
                    "chemin_sortie": { "type": "string", "description": "Fichier a creer." },
                    "dossier": dossier
                },
                "required": ["chemin_jetonise", "chemin_sortie"],
                "additionalProperties": false
            }
        }
    ])
}

impl Serveur {
    /// None pour une notification : elle n'attend pas de reponse.
    fn traiter(&mut self, ligne: &str) -> Option<Value> {
        let requete: Value = match serde_json::from_str(ligne) {
            Ok(v) => v,
            Err(_) => return Some(erreur(Value::Null, -32700, "JSON invalide")),
        };
        let id = requete.get("id").cloned()?;
        let params = &requete["params"];
        let resultat = match requete["method"].as_str() {
            Some("initialize") => json!({
                "protocolVersion": params["protocolVersion"].as_str().unwrap_or(PROTOCOLE),
                "capabilities": { "tools": {} },
                "serverInfo": { "name": "noirci", "version": env!("CARGO_PKG_VERSION") },
                "instructions": "Pour tout fichier contenant des donnees personnelles, \
                    utiliser anonymiser_fichier au lieu de le lire, puis \
                    restaurer_vers_fichier pour produire le document final."
            }),
            Some("ping") => json!({}),
            Some("tools/list") => json!({ "tools": outils() }),
            Some("tools/call") => {
                let arguments = &params["arguments"];
                let rendu = match params["name"].as_str() {
                    Some("anonymiser_fichier") => self.anonymiser(arguments),
                    Some("restaurer_vers_fichier") => self.restaurer(arguments),
                    _ => return Some(erreur(id, -32602, "outil inconnu")),
                };
                match rendu {
                    Ok(textes) => json!({
                        "content": textes.iter()
                            .map(|t| json!({ "type": "text", "text": t }))
                            .collect::<Vec<_>>(),
                        "isError": false
                    }),
                    Err(message) => json!({
                        "content": [{ "type": "text", "text": message }],
                        "isError": true
                    }),
                }
            }
            _ => return Some(erreur(id, -32601, "methode inconnue")),
        };
        Some(json!({ "jsonrpc": "2.0", "id": id, "result": resultat }))
    }

    /// Chemin reel d'un fichier autorise, liens symboliques resolus.
    fn autoriser(&self, chemin: &Path) -> Result<(), String> {
        if chemin.starts_with(&self.tables) {
            return Err("refus : le dossier des tables de correspondance est interdit".into());
        }
        if !self.racines.iter().any(|r| chemin.starts_with(r)) {
            return Err(format!(
                "refus : {} est hors des dossiers autorises (option --racine du serveur)",
                chemin.display()
            ));
        }
        Ok(())
    }

    fn lire(&self, chemin: &str) -> Result<String, String> {
        let reel = Path::new(chemin)
            .canonicalize()
            .map_err(|e| format!("fichier introuvable ({chemin}) : {e}"))?;
        self.autoriser(&reel)?;
        let taille = std::fs::metadata(&reel).map_err(|e| e.to_string())?.len();
        if taille > TAILLE_MAX {
            return Err(format!("fichier trop gros ({taille} octets, maximum {TAILLE_MAX})"));
        }
        std::fs::read_to_string(&reel)
            .map_err(|e| format!("lecture impossible, texte UTF-8 attendu ({chemin}) : {e}"))
    }

    fn charger_table(&self, arguments: &Value) -> Result<(String, PathBuf, Table), String> {
        let dossier = arguments["dossier"].as_str().unwrap_or("defaut");
        if dossier.is_empty()
            || !dossier.chars().all(|c| c.is_alphanumeric() || c == '-' || c == '_')
        {
            return Err("nom de dossier invalide : lettres, chiffres, - et _ seulement".into());
        }
        let chemin = self.tables.join(format!("{dossier}.json"));
        let table = match std::fs::read_to_string(&chemin) {
            Ok(brut) => {
                let mut t: Table = serde_json::from_str(&brut)
                    .map_err(|_| format!("table du dossier {dossier} illisible"))?;
                t.reconstruire();
                t
            }
            Err(e) if e.kind() == io::ErrorKind::NotFound => Table::new(),
            Err(e) => return Err(format!("table du dossier {dossier} : {e}")),
        };
        Ok((dossier.to_string(), chemin, table))
    }

    fn anonymiser(&mut self, arguments: &Value) -> Result<Vec<String>, String> {
        // sans modele les noms passeraient en clair dans la conversation : ici
        // on refuse, a moins que l'utilisateur l'ait demande
        if self.pipeline.ner.is_none() && !self.sans_modele {
            return Err("refus : modele absent ou inutilisable, les noms ne seraient pas \
                        masques. Indiquer NOIRCI_MODELE, ou lancer le serveur avec \
                        --sans-modele en connaissance de cause."
                .into());
        }
        let chemin = arguments["chemin"].as_str().ok_or("argument chemin manquant")?;
        let (dossier, chemin_table, table) = self.charger_table(arguments)?;
        let texte = self.lire(chemin)?;
        let spans = self.pipeline.detecter(&texte)?;
        if self.pipeline.echec_modele.is_some() {
            return Err("refus : l'inference a echoue, les noms ne seraient pas masques".into());
        }
        let resultat = table::masquer(&texte, &spans, table);
        let serialisee = serde_json::to_string_pretty(&resultat.table).map_err(|e| e.to_string())?;
        prive::ecrire(&chemin_table, serialisee.as_bytes())
            .map_err(|e| format!("ecriture de la table : {e}"))?;
        Ok(vec![
            resultat.texte,
            format!("{} mentions masquees, dossier « {dossier} ».", spans.len()),
        ])
    }

    fn restaurer(&mut self, arguments: &Value) -> Result<Vec<String>, String> {
        let source = arguments["chemin_jetonise"].as_str().ok_or("argument chemin_jetonise manquant")?;
        let cible = arguments["chemin_sortie"].as_str().ok_or("argument chemin_sortie manquant")?;
        let (dossier, _, table) = self.charger_table(arguments)?;
        if table.jetons.is_empty() {
            return Err(format!("aucune table pour le dossier « {dossier} »"));
        }
        let texte = self.lire(source)?;

        let cible_demandee = Path::new(cible);
        let parent = match cible_demandee.parent() {
            Some(p) if !p.as_os_str().is_empty() => p,
            _ => Path::new("."),
        };
        let nom = cible_demandee.file_name().ok_or("chemin_sortie sans nom de fichier")?;
        let reelle = parent
            .canonicalize()
            .map_err(|e| format!("dossier de sortie introuvable : {e}"))?
            .join(nom);
        self.autoriser(&reelle)?;

        let rapport = table::restaurer(&texte, &table);
        prive::creer(&reelle, rapport.texte.as_bytes()).map_err(|e| match e.kind() {
            io::ErrorKind::AlreadyExists => format!("refus : {cible} existe deja"),
            _ => format!("ecriture de {cible} : {e}"),
        })?;
        let mut message = format!(
            "Fichier ecrit : {} ({} jetons restaures). Ne pas le relire.",
            reelle.display(),
            rapport.restaures
        );
        if !rapport.jetons_inconnus.is_empty() {
            message.push_str(&format!(
                " Jetons absents de la table, laisses tels quels : {}.",
                rapport.jetons_inconnus.join(", ")
            ));
        }
        Ok(vec![message])
    }
}

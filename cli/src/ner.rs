//! Reconnaissance d'entites : notre CamemBERT reentraine, en ONNX int8.
//!
//! C'est ce qui manquait au binaire : les noms de personnes et de societes
//! ecrits en clair, que la couche deterministe ne peut pas voir.
//!
//! Deux details qui n'en sont pas :
//!
//! 1. FENETRAGE. Le tokenizer sauve apres un entrainement embarque une
//!    troncature silencieuse. Sans fenetrage, la fin de tout document long
//!    n'est jamais analysee : les signatures d'email, donc les noms et les
//!    telephones, passent en clair. Ce bug est reste invisible sur les
//!    benchmarks synthetiques, qui sont courts, et n'est apparu que sur de
//!    vrais courriels.
//!
//! 2. RECALAGE SUR LES MOTS. Le modele coupe parfois en plein sous-token
//!    (« Arthur Sam|son »). Un nom a moitie masque est une fuite, pas un
//!    demi-succes : on etend le span jusqu'aux frontieres de mot.

use crate::detect::Span;
use crate::regles::{correspond, regles, trouver};
use crate::texte::{self, Occupation, Points};
use ndarray::Array2;
use ort::session::{builder::GraphOptimizationLevel, Session};
use ort::value::TensorRef;
use std::collections::HashMap;
use std::path::Path;
use tokenizers::Tokenizer;

pub struct Ner {
    tokenizer: Tokenizer,
    session: Session,
    id2label: HashMap<usize, String>,
    bos: u32,
    eos: u32,
}

impl Ner {
    pub fn charger(dossier: &Path) -> Result<Self, String> {
        let chemin_tok = dossier.join("tokenizer.json");
        let mut tokenizer = Tokenizer::from_file(&chemin_tok)
            .map_err(|e| format!("tokenizer illisible ({}) : {e}", chemin_tok.display()))?;
        // la troncature embarquee dans le fichier couperait les documents
        // longs en silence : on la retire, le fenetrage s'en charge
        tokenizer.with_truncation(None).ok();
        tokenizer.with_padding(None);

        let config: serde_json::Value = serde_json::from_str(
            &std::fs::read_to_string(dossier.join("config.json"))
                .map_err(|e| format!("config.json illisible : {e}"))?,
        )
        .map_err(|e| format!("config.json invalide : {e}"))?;

        let id2label = config["id2label"]
            .as_object()
            .ok_or("config.json sans id2label")?
            .iter()
            .filter_map(|(k, v)| Some((k.parse().ok()?, v.as_str()?.to_string())))
            .collect();

        let mut constructeur = Session::builder()
            .map_err(|e| format!("session ONNX : {e}"))?
            .with_optimization_level(GraphOptimizationLevel::All)
            .map_err(|e| format!("optimisation : {e}"))?;
        if let Some(fils) = std::env::var("NOIRCI_FILS").ok().and_then(|v| v.parse().ok()) {
            constructeur = constructeur
                .with_intra_threads(fils)
                .map_err(|e| format!("fils d'inference : {e}"))?;
        }
        let session = constructeur
            .commit_from_file(dossier.join("model_int8.onnx"))
            .map_err(|e| format!("chargement du modele : {e}"))?;

        let bos = tokenizer.token_to_id("<s>").unwrap_or(5);
        let eos = tokenizer.token_to_id("</s>").unwrap_or(6);

        Ok(Self { tokenizer, session, id2label, bos, eos })
    }

    /// Comme la reference : une passe sur le texte, une seconde sur le texte
    /// a casse reparee (bruit OCR) qui ne complete que les trous, puis on ne
    /// garde que ce en quoi on a confiance (NOIRCI_TYPES, NOIRCI_CONFIRM).
    pub fn detecter(&mut self, texte: &str) -> Result<Vec<Span>, String> {
        let mut spans = self.detecter_brut(texte)?;
        let repare = reparer_casse(texte)?;
        if repare != texte {
            let points = Points::new(texte);
            let points_repare = Points::new(&repare);
            let mut occupe = Occupation::new(texte.len(), &spans);
            for s in self.detecter_brut(&repare)? {
                let debut = points.octet(points_repare.de_octet(s.debut));
                let fin = points.octet(points_repare.de_octet(s.fin));
                if occupe.libre(debut, fin) {
                    occupe.occuper(debut, fin);
                    spans.push(Span::de(texte, debut, fin, &s.type_));
                }
            }
            spans.sort_by_key(|s| s.debut);
        }

        let r = regles();
        let mut gardes = Vec::new();
        for s in spans {
            let confiance = r.noirci_types.contains(&s.type_)
                || match r.noirci_confirme.get(&s.type_) {
                    Some(indice) => correspond(indice, &s.valeur)?,
                    None => false,
                };
            // avant le decoupage : une fausse URL ne doit pas entamer le nom voisin
            if confiance && !crate::outils::invraisemblable(&s) {
                gardes.push(s);
            }
        }
        Ok(gardes)
    }

    fn detecter_brut(&mut self, texte: &str) -> Result<Vec<Span>, String> {
        // positions en points de code, converties ensuite en octets
        let encodage = self
            .tokenizer
            .encode_char_offsets(texte, false)
            .map_err(|e| format!("tokenisation : {e}"))?;
        let ids = encodage.get_ids();
        if ids.is_empty() {
            return Ok(Vec::new());
        }
        let points = Points::new(texte);
        let offsets: Vec<(usize, usize)> = encodage
            .get_offsets()
            .iter()
            .map(|&(d, f)| (points.octet(d), points.octet(f)))
            .collect();

        let etiquettes = self.etiqueter(ids)?;
        let mut spans = decoder_bio(&offsets, &etiquettes);
        recaler(texte, &mut spans);
        Ok(fusionner(texte, spans))
    }

    /// Une etiquette par token, obtenue en n'exploitant que la partie
    /// CENTRALE de chaque fenetre : les bords sont mal contextualises.
    fn etiqueter(&mut self, ids: &[u32]) -> Result<Vec<Option<String>>, String> {
        let mut etiquettes: Vec<Option<String>> = vec![None; ids.len()];
        let (fenetre, recouvrement) = (regles().fenetre_modele, regles().recouvrement);
        let pas = fenetre - recouvrement;
        let mut debut = 0usize;

        loop {
            let fin = (debut + fenetre).min(ids.len());
            let garde_de = if debut == 0 { debut } else { debut + recouvrement / 2 };
            let garde_a = if fin == ids.len() { fin } else { fin - recouvrement / 2 };

            let mut morceau: Vec<i64> = Vec::with_capacity(fin - debut + 2);
            morceau.push(self.bos as i64);
            morceau.extend(ids[debut..fin].iter().map(|&i| i as i64));
            morceau.push(self.eos as i64);

            let n = morceau.len();
            let entree = Array2::from_shape_vec((1, n), morceau)
                .map_err(|e| format!("forme du tenseur : {e}"))?;
            let masque = Array2::<i64>::ones((1, n));

            let sorties = self
                .session
                .run(ort::inputs![
                    "input_ids" => TensorRef::from_array_view(&entree).map_err(|e| e.to_string())?,
                    "attention_mask" => TensorRef::from_array_view(&masque).map_err(|e| e.to_string())?,
                ])
                .map_err(|e| format!("inference : {e}"))?;

            let (forme, donnees) = sorties["logits"]
                .try_extract_tensor::<f32>()
                .map_err(|e| format!("lecture des logits : {e}"))?;
            let classes = forme[2] as usize;

            for position in garde_de..garde_a {
                let ligne = position - debut + 1;
                let base = ligne * classes;
                // le PREMIER maximum, comme argmax
                let meilleur = (1..classes).fold(0, |m, c| {
                    if donnees[base + c] > donnees[base + m] { c } else { m }
                });
                etiquettes[position] = self.id2label.get(&meilleur).cloned();
            }

            if fin == ids.len() {
                break;
            }
            debut += pas;
        }
        Ok(etiquettes)
    }
}

fn decoder_bio(offsets: &[(usize, usize)], etiquettes: &[Option<String>]) -> Vec<Span> {
    let mut spans: Vec<Span> = Vec::new();
    let mut ouvert = false;

    for (i, (debut, fin)) in offsets.iter().enumerate() {
        let etiquette = match etiquettes.get(i).and_then(|e| e.as_deref()) {
            Some(e) if e != "O" && debut != fin => e,
            _ => {
                ouvert = false;
                continue;
            }
        };
        let (prefixe, type_) = etiquette.split_once('-').unwrap_or(("B", etiquette));

        if ouvert && prefixe == "I" && spans.last().map(|s| s.type_.as_str()) == Some(type_) {
            spans.last_mut().unwrap().fin = *fin;
        } else {
            spans.push(Span {
                debut: *debut,
                fin: *fin,
                type_: type_.to_string(),
                valeur: String::new(),
            });
            ouvert = true;
        }
    }
    spans
}

/// « ArtHur », « MARÉChAL » -> « Arthur », « Maréchal », longueur conservee.
fn reparer_casse(texte: &str) -> Result<String, String> {
    let mut sortie = String::with_capacity(texte.len());
    let mut position = 0;
    for m in trouver(&regles().casse_suspecte, texte)? {
        let mot = m.as_str();
        if texte::longueur(mot) < 3 || minuscules(mot) || capitales(mot) || titre(mot) {
            continue;
        }
        let mut cars = mot.chars();
        let premier = cars.next().into_iter().flat_map(char::to_uppercase);
        let repare: String = premier.chain(cars.as_str().to_lowercase().chars()).collect();
        if texte::longueur(&repare) != texte::longueur(mot) {
            continue;
        }
        sortie.push_str(&texte[position..m.start()]);
        sortie.push_str(&repare);
        position = m.end();
    }
    sortie.push_str(&texte[position..]);
    Ok(sortie)
}

// equivalents de str.islower, isupper et istitle
fn minuscules(mot: &str) -> bool {
    mot.chars().any(char::is_lowercase) && !mot.chars().any(char::is_uppercase)
}

fn capitales(mot: &str) -> bool {
    mot.chars().any(char::is_uppercase) && !mot.chars().any(char::is_lowercase)
}

fn titre(mot: &str) -> bool {
    let (mut precede, mut vu) = (false, false);
    for c in mot.chars() {
        if c.is_uppercase() {
            if precede {
                return false;
            }
            (precede, vu) = (true, true);
        } else if c.is_lowercase() {
            if !precede {
                return false;
            }
            vu = true;
        } else {
            precede = false;
        }
    }
    vu
}

fn recaler(texte: &str, spans: &mut [Span]) {
    let mot = |c: Option<char>| c.is_some_and(texte::alnum);
    for span in spans.iter_mut() {
        while mot(texte::a(texte, span.debut)) && mot(texte::avant(texte, span.debut)) {
            span.debut -= texte::avant(texte, span.debut).map_or(1, char::len_utf8);
        }
        while mot(texte::avant(texte, span.fin)) && mot(texte::a(texte, span.fin)) {
            span.fin += texte::a(texte, span.fin).map_or(1, char::len_utf8);
        }
        // « +41 21… » : le signe fait partie du numero
        if span.type_ == "PHONE" && texte::avant(texte, span.debut) == Some('+') {
            span.debut -= 1;
        }
    }
}

/// « Claire » et « Baudry » separes d'une espace forment une seule personne.
/// Deux spans de meme type que le recalage fait se chevaucher fusionnent.
fn fusionner(texte: &str, spans: Vec<Span>) -> Vec<Span> {
    let jointures = &regles().jointures;
    let mut sortie: Vec<Span> = Vec::new();

    for mut span in spans {
        let fusionnable = sortie.last().is_some_and(|precedent| {
            precedent.type_ == span.type_
                && texte
                    .get(precedent.fin..span.debut)
                    .unwrap_or("")
                    .chars()
                    .all(|c| jointures.contains(&c))
        });
        if fusionnable {
            let precedent = sortie.last_mut().unwrap();
            precedent.fin = precedent.fin.max(span.fin);
            precedent.valeur = texte[precedent.debut..precedent.fin].to_string();
        } else {
            span.valeur = texte[span.debut..span.fin].to_string();
            sortie.push(span);
        }
    }
    sortie
}

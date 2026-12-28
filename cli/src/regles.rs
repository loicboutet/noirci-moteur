//! Les regles de la reference Python, exportees par
//! engine/parite/generer_regles.py et embarquees dans le binaire.
//!
//! Aucun motif n'est recopie a la main ici : c'est la recopie qui avait fait
//! diverger le binaire. On traduit seulement les quelques ecritures dont le
//! sens differe entre `re` et les crates regex (\w en particulier).

use fancy_regex::{Regex, RegexBuilder};
use serde::Deserialize;
use std::collections::{BTreeMap, HashSet};
use std::sync::OnceLock;

const BRUT: &str = include_str!("donnees/regles.json");
const MOT: &str = r"\p{L}\p{N}_";

#[derive(Deserialize)]
pub struct Entree {
    m: String,
    i: bool,
}

#[derive(Deserialize)]
struct EntreeMotif {
    #[serde(rename = "type")]
    type_: String,
    m: String,
    i: bool,
    contexte: Option<String>,
}

#[derive(Deserialize)]
struct Fichier {
    motifs: Vec<EntreeMotif>,
    fenetre_contexte: usize,
    commune_candidat: Entree,
    commune_contexte: Entree,
    commune_fenetre: usize,
    titres: String,
    liste: Entree,
    separateur: Entree,
    mots_liste: Vec<String>,
    types_repetes: Vec<String>,
    types_enumeration: Vec<String>,
    casse_suspecte: Entree,
    apres_montant: Entree,
    invraisemblables: BTreeMap<String, Entree>,
    mots_courants: Vec<String>,
    separateur_outils: Entree,
    types_en_clair: Vec<String>,
    naissance: Entree,
    naissance_fenetre: usize,
    numero: Entree,
    voie: Entree,
    noirci_types: Vec<String>,
    noirci_confirme: BTreeMap<String, Entree>,
    jointures: String,
    dossier_modele: String,
    fenetre_modele: usize,
    recouvrement: usize,
}

pub struct Motif {
    pub type_: String,
    pub regex: Regex,
    pub contexte: Option<Regex>,
}

pub struct Regles {
    pub motifs: Vec<Motif>,
    pub fenetre_contexte: usize,
    pub commune_candidat: Regex,
    pub commune_contexte: Regex,
    pub commune_fenetre: usize,
    pub titres: String,
    pub titre_seul: Regex,
    pub liste: Regex,
    pub separateur: Regex,
    pub mots_liste: Vec<String>,
    pub types_repetes: Vec<String>,
    pub types_enumeration: Vec<String>,
    pub casse_suspecte: Regex,
    pub apres_montant: Regex,
    /// valeurs qui ne peuvent pas etre une donnee, par type
    pub invraisemblables: BTreeMap<String, Regex>,
    pub mots_courants: HashSet<String>,
    pub separateur_outils: Regex,
    pub types_en_clair: Vec<String>,
    pub naissance: Regex,
    pub naissance_fenetre: usize,
    pub numero: Regex,
    pub voie: Regex,
    pub noirci_types: Vec<String>,
    pub noirci_confirme: BTreeMap<String, Regex>,
    pub jointures: Vec<char>,
    /// nom du dossier du modele, sous models/
    pub dossier_modele: String,
    pub fenetre_modele: usize,
    pub recouvrement: usize,
}

/// Source d'un motif Python -> source equivalente en Rust.
pub fn traduire(source: &str) -> String {
    let source = source.replace(r"[^\W\d_]", r"[\p{L}\p{Nl}\p{No}]");
    let mut sortie = String::with_capacity(source.len() * 2);
    let mut classe = false;
    // vrai juste apres « [ » ou « [^ » : un « ] » y serait litteral
    let mut debut_classe = false;
    let mut cars = source.chars().peekable();
    while let Some(c) = cars.next() {
        if c == '\\' {
            match cars.next() {
                Some('w') if classe => sortie.push_str(MOT),
                Some('w') => sortie.push_str(&format!("[{MOT}]")),
                Some(q @ ('"' | '\'')) => sortie.push(q),
                Some(d) => {
                    sortie.push('\\');
                    sortie.push(d);
                }
                None => sortie.push('\\'),
            }
            debut_classe = false;
            continue;
        }
        if classe {
            if c == ']' && !debut_classe {
                classe = false;
                sortie.push(c);
            } else if c == '[' {
                sortie.push_str(r"\[");
            } else {
                sortie.push(c);
            }
            debut_classe = false;
        } else {
            sortie.push(c);
            if c == '[' {
                classe = true;
                debut_classe = true;
                if cars.peek() == Some(&'^') {
                    sortie.push(cars.next().unwrap());
                }
            }
        }
    }
    sortie
}

pub fn compiler(source: &str, insensible: bool) -> Result<Regex, String> {
    let prefixe = if insensible { "(?i)" } else { "" };
    RegexBuilder::new(&format!("{prefixe}{}", traduire(source)))
        // le retour arriere n'intervient que sur les motifs a regard ; la
        // limite par defaut est trop basse pour un long document
        .backtrack_limit(50_000_000)
        .build()
        .map_err(|e| format!("motif invalide {source:?} : {e}"))
}

fn motif(e: &Entree) -> Regex {
    compiler(&e.m, e.i).unwrap_or_else(|erreur| panic!("{erreur}"))
}

/// Les regles compilees, une fois pour toutes. Le fichier est embarque : une
/// erreur ici est un defaut de construction, que les tests attrapent.
pub fn regles() -> &'static Regles {
    static R: OnceLock<Regles> = OnceLock::new();
    R.get_or_init(|| {
        let f: Fichier = serde_json::from_str(BRUT).expect("regles.json illisible");
        let compile = |s: &str, i: bool| compiler(s, i).unwrap_or_else(|e| panic!("{e}"));
        Regles {
            motifs: f
                .motifs
                .iter()
                .map(|e| Motif {
                    type_: e.type_.clone(),
                    regex: compile(&e.m, e.i),
                    contexte: e.contexte.as_deref().map(|c| compile(c, true)),
                })
                .collect(),
            fenetre_contexte: f.fenetre_contexte,
            commune_candidat: motif(&f.commune_candidat),
            commune_contexte: motif(&f.commune_contexte),
            commune_fenetre: f.commune_fenetre,
            titre_seul: compile(&format!("^{}$", f.titres), false),
            titres: f.titres,
            liste: motif(&f.liste),
            separateur: motif(&f.separateur),
            mots_liste: f.mots_liste,
            types_repetes: f.types_repetes,
            types_enumeration: f.types_enumeration,
            casse_suspecte: motif(&f.casse_suspecte),
            apres_montant: motif(&f.apres_montant),
            invraisemblables: f
                .invraisemblables
                .iter()
                .map(|(t, e)| (t.clone(), motif(e)))
                .collect(),
            mots_courants: f.mots_courants.into_iter().collect(),
            separateur_outils: motif(&f.separateur_outils),
            types_en_clair: f.types_en_clair,
            naissance: motif(&f.naissance),
            naissance_fenetre: f.naissance_fenetre,
            numero: motif(&f.numero),
            voie: motif(&f.voie),
            noirci_types: f.noirci_types,
            noirci_confirme: f
                .noirci_confirme
                .iter()
                .map(|(t, e)| (t.clone(), motif(e)))
                .collect(),
            jointures: f.jointures.chars().collect(),
            dossier_modele: f.dossier_modele,
            fenetre_modele: f.fenetre_modele,
            recouvrement: f.recouvrement,
        }
    })
}

/// Toutes les correspondances. Un motif qui abandonne (limite de retour
/// arriere) est une erreur : se taire laisserait passer des donnees.
pub fn trouver<'t>(regex: &Regex, texte: &'t str) -> Result<Vec<fancy_regex::Match<'t>>, String> {
    regex
        .find_iter(texte)
        .map(|m| m.map_err(|e| format!("motif abandonne : {e}")))
        .collect()
}

pub fn correspond(regex: &Regex, texte: &str) -> Result<bool, String> {
    regex.is_match(texte).map_err(|e| format!("motif abandonne : {e}"))
}

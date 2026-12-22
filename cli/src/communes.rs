//! Repertoire des communes francaises (geo.api.gouv.fr / COG INSEE).
//! Port de bench/detect/gazetteer.py.
//!
//! Regle de decision :
//! - nom en PLUSIEURS mots ou a trait d'union (« Saint-Denis ») : decide
//!   seul, la collision avec un mot commun est improbable ;
//! - nom en UN mot (« Paris », mais aussi « Baron » ou « Aubin » qui sont
//!   des patronymes) : un mot de contexte est exige avant.

use crate::detect::Span;
use crate::regles::{correspond, regles, trouver};
use crate::texte;
use regex::Regex;
use std::collections::HashSet;
use std::sync::OnceLock;

const BRUT: &str = include_str!("donnees/gazetteer_communes.txt");

struct Index {
    multi: HashSet<String>,
    mono: HashSet<String>,
    mots_max: usize,
}

fn normaliser(s: &str) -> String {
    static SEPARATEURS: OnceLock<Regex> = OnceLock::new();
    let separateurs = SEPARATEURS.get_or_init(|| Regex::new("[- ']+").unwrap());
    let s = s
        .replace("St-", "Saint-")
        .replace("Ste-", "Sainte-")
        .replace("St ", "Saint ")
        .replace("Ste ", "Sainte ");
    separateurs
        .replace_all(&texte::sans_accents(&s), " ")
        .to_lowercase()
        .trim()
        .to_string()
}

fn index() -> &'static Index {
    static INDEX: OnceLock<Index> = OnceLock::new();
    INDEX.get_or_init(|| {
        let mut i = Index { multi: HashSet::new(), mono: HashSet::new(), mots_max: 1 };
        for nom in BRUT.lines() {
            let cle = normaliser(nom);
            let mots = cle.split_whitespace().count();
            i.mots_max = i.mots_max.max(mots);
            if mots > 1 {
                i.multi.insert(cle);
            } else {
                i.mono.insert(cle);
            }
        }
        i
    })
}

pub fn detecter(texte: &str) -> Result<Vec<Span>, String> {
    static MOT_DE_NOM: OnceLock<Regex> = OnceLock::new();
    let mot_de_nom = MOT_DE_NOM.get_or_init(|| Regex::new(r"[\p{L}\p{N}_À-ÿœŒ']+").unwrap());
    let index = index();
    let r = regles();
    let mut spans = Vec::new();

    for m in trouver(&r.commune_candidat, texte)? {
        let debut = m.start();
        let morceaux = m.as_str().split(['-', ' ']).filter(|w| !w.is_empty()).count();
        let fins: Vec<usize> = mot_de_nom.find_iter(m.as_str()).map(|w| debut + w.end()).collect();
        // du plus long prefixe au plus court : « Aix en Provence » avant « Aix »
        for n in (1..=morceaux.min(index.mots_max)).rev() {
            let fin = fins.get(n - 1).copied().unwrap_or(debut);
            let cle = normaliser(&texte[debut..fin]);
            if index.multi.contains(&cle) {
                spans.push(Span::de(texte, debut, fin, "CITY"));
                break;
            }
            if index.mono.contains(&cle) {
                let avant = texte::fenetre_avant(texte, debut, r.commune_fenetre);
                if correspond(&r.commune_contexte, avant)? {
                    spans.push(Span::de(texte, debut, fin, "CITY"));
                }
                break;
            }
        }
    }
    Ok(spans)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn villes(t: &str) -> Vec<String> {
        detecter(t).unwrap().into_iter().map(|s| s.valeur).collect()
    }

    #[test]
    fn un_nom_a_trait_d_union_decide_seul() {
        assert!(villes("Le siege est a Saint-Denis.").contains(&"Saint-Denis".to_string()));
    }

    #[test]
    fn un_mono_mot_exige_du_contexte() {
        assert!(villes("Bureau à Paris.").contains(&"Paris".to_string()));
        // « Baron » est une commune ET un patronyme : sans contexte, on
        // s'abstient plutot que de masquer un nom de famille en ville
        assert!(!villes("M. Baron a signé.").contains(&"Baron".to_string()));
    }

    #[test]
    fn le_repertoire_est_bien_charge() {
        let i = index();
        assert!(i.multi.len() + i.mono.len() > 30_000, "32 734 communes attendues");
    }
}

//! Le vrai type des dates et des montants, port de bench/detect/precision.py.
//!
//! La couche motifs type DATE une date de naissance, ou le nom de « Jean
//! Avril ». Le modele, le vocabulaire local ou le texte juste avant disent
//! mieux. Rien n'est jamais retire.

use crate::detect::Span;
use crate::regles::{correspond, regles};
use crate::{outils, texte};
use std::collections::HashMap;

fn en_clair(type_: &str) -> bool {
    regles().types_en_clair.iter().any(|t| t == type_)
}

/// `indices` : le vocabulaire local et le modele, avant decoupage.
pub fn preciser(texte: &str, spans: &mut [Span], indices: &[Span]) -> Result<(), String> {
    let mut corriges: HashMap<String, String> = HashMap::new();
    for s in spans.iter_mut().filter(|s| en_clair(&s.type_)) {
        if let Some(type_) = type_precis(texte, s, indices)? {
            corriges.entry(s.valeur.clone()).or_insert_with(|| type_.clone());
            s.type_ = type_;
        }
    }
    // la meme valeur ailleurs dans le document est la meme donnee
    for s in spans.iter_mut().filter(|s| en_clair(&s.type_)) {
        if let Some(type_) = corriges.get(&s.valeur) {
            s.type_ = type_.clone();
        }
    }
    Ok(())
}

fn type_precis(texte: &str, s: &Span, indices: &[Span]) -> Result<Option<String>, String> {
    let r = regles();
    for i in indices.iter().filter(|i| !en_clair(&i.type_)) {
        if i.type_ == "DATE_BIRTH" {
            if s.type_ == "DATE" && i.debut < s.fin && s.debut < i.fin {
                return Ok(Some(i.type_.clone()));
            }
        } else if i.debut <= s.debut && s.fin <= i.fin {
            // un type que le filtre final rejetterait ferait perdre le span
            let essai = Span { type_: i.type_.clone(), ..s.clone() };
            if !outils::filtrer(vec![essai]).is_empty() {
                return Ok(Some(i.type_.clone()));
            }
        }
    }
    if s.type_ == "AMOUNT" && correspond(&r.numero, &s.valeur)? {
        return Ok(Some("REF".into()));
    }
    if s.type_ != "DATE" {
        return Ok(None);
    }
    let avant = texte::fenetre_avant(texte, s.debut, r.naissance_fenetre);
    if correspond(&r.naissance, avant)? {
        return Ok(Some("DATE_BIRTH".into()));
    }
    Ok(correspond(&r.voie, avant)?.then(|| "ADDRESS".into()))
}

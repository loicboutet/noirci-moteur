//! Couche deterministe : motifs et sommes de controle.
//!
//! Port de bench/detect/regex_layer.py. Les motifs viennent du fichier de
//! regles ; ce module ne porte que l'algorithme : variantes OCR et sauts de
//! ligne aplatis, validation par cle, contexte, resolution des
//! chevauchements.

use crate::checksums;
use crate::regles::{correspond, regles};
use crate::texte::{self, Occupation};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;

/// Une entite detectee. `debut` et `fin` sont des positions en octets a
/// l'interieur du programme, en points de code une fois sorties.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Span {
    pub debut: usize,
    pub fin: usize,
    #[serde(rename = "type")]
    pub type_: String,
    pub valeur: String,
}

impl Span {
    pub fn de(texte: &str, debut: usize, fin: usize, type_: &str) -> Self {
        Self { debut, fin, type_: type_.to_string(), valeur: texte[debut..fin].to_string() }
    }
}

/// Types dont la valeur est faite de mots : on ne les recolle pas a travers
/// un saut de ligne.
const PAS_APLATIS: [&str; 8] = [
    "ADDRESS", "COMPANY", "CITY", "URL", "REF", "USERAGENT", "SECRET", "AGE",
];

/// Corrige les confusions OCR token par token (tokens ASCII, remplacements
/// ASCII : les positions ne bougent pas).
fn normaliser_ocr(texte: &str) -> String {
    let mut octets = texte.as_bytes().to_vec();
    let mut i = 0;
    while i < octets.len() {
        if !octets[i].is_ascii_alphanumeric() {
            i += 1;
            continue;
        }
        let mut j = i;
        while j < octets.len() && octets[j].is_ascii_alphanumeric() {
            j += 1;
        }
        if j - i >= 2 {
            let chiffres = octets[i..j].iter().filter(|b| b.is_ascii_digit()).count();
            let vers_chiffres = chiffres * 2 >= j - i;
            for b in &mut octets[i..j] {
                *b = if vers_chiffres {
                    match *b {
                        b'O' | b'o' => b'0',
                        b'l' | b'I' => b'1',
                        b'S' | b's' => b'5',
                        b'B' | b'b' => b'8',
                        autre => autre,
                    }
                } else {
                    match *b {
                        b'0' => b'o',
                        b'1' => b'l',
                        b'5' => b's',
                        b'8' => b'b',
                        autre => autre,
                    }
                };
            }
        }
        i = j;
    }
    String::from_utf8(octets).expect("seuls des octets ASCII ont change")
}

fn valide(type_: &str, valeur: &str) -> bool {
    match type_ {
        "IBAN" => checksums::iban(valeur),
        "NIR" => checksums::nir(valeur),
        "SIRET" => checksums::siret(valeur),
        "TVA" => checksums::tva_fr(valeur),
        "SIREN" => checksums::siren(valeur),
        "CARD" => checksums::carte(valeur),
        "IP" => checksums::ip(valeur),
        _ => true,
    }
}

fn balayer(variante: &str, origine: &str) -> Result<Vec<Span>, String> {
    let r = regles();
    let mut sortie = Vec::new();
    for motif in &r.motifs {
        for capture in motif.regex.captures_iter(variante) {
            let capture = capture.map_err(|e| format!("motif {} abandonne : {e}", motif.type_))?;
            let tout = capture.get(0).expect("groupe 0");
            // si le motif a un groupe, le span est le groupe 1 : le mot-cle
            // declencheur reste en clair
            let Some(valeur) = capture.get(if capture.len() > 1 { 1 } else { 0 }) else {
                continue;
            };
            if valeur.as_str().is_empty() || !valide(&motif.type_, valeur.as_str()) {
                continue;
            }
            if let Some(contexte) = &motif.contexte {
                let avant = texte::fenetre_avant(variante, tout.start(), r.fenetre_contexte);
                if !correspond(contexte, avant)? {
                    continue;
                }
            }
            sortie.push(Span::de(origine, valeur.start(), valeur.end(), &motif.type_));
        }
    }
    Ok(sortie)
}

pub fn detecter(original: &str) -> Result<Vec<Span>, String> {
    // variantes de meme longueur : correction OCR, et sauts de ligne aplatis
    // (une valeur coupee par un \n dans un PDF doit etre detectee)
    let mut variantes = vec![original.to_string()];
    for base in [original.to_string(), normaliser_ocr(original)] {
        for v in [base.clone(), base.replace('\n', " ")] {
            if !variantes.contains(&v) {
                variantes.push(v);
            }
        }
    }

    let mut candidats = balayer(original, original)?;
    let mut vus: HashSet<(usize, usize, String)> = candidats
        .iter()
        .map(|c| (c.debut, c.fin, c.type_.clone()))
        .collect();
    for variante in &variantes[1..] {
        let aplatie = original.contains('\n') && !variante.contains('\n');
        for c in balayer(variante, original)? {
            if aplatie && PAS_APLATIS.contains(&c.type_.as_str()) {
                continue;
            }
            if vus.insert((c.debut, c.fin, c.type_.clone())) {
                candidats.push(c);
            }
        }
    }

    // le span le plus long gagne ; a longueur egale, premier arrive (le tri
    // est stable et l'ordre de declaration des motifs fait la priorite)
    candidats.sort_by_cached_key(|c| {
        (std::cmp::Reverse(texte::longueur(&original[c.debut..c.fin])), c.debut)
    });
    let mut occupe = Occupation::new(original.len(), &[]);
    let mut gardes = Vec::new();
    for c in candidats {
        if occupe.libre(c.debut, c.fin) {
            occupe.occuper(c.debut, c.fin);
            gardes.push(c);
        }
    }
    gardes.sort_by_key(|s| s.debut);
    Ok(gardes)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn types(texte: &str) -> Vec<String> {
        detecter(texte)
            .unwrap()
            .into_iter()
            .map(|s| format!("{}:{}", s.type_, s.valeur))
            .collect()
    }

    #[test]
    fn identifiants_a_cle_valide() {
        assert!(types("SIRET 316 053 057 04008").contains(&"SIRET:316 053 057 04008".into()));
        assert!(types("IBAN FR7682113815635002643542726")
            .iter()
            .any(|t| t.starts_with("IBAN:")));
    }

    #[test]
    fn cle_invalide_rejetee() {
        assert!(!types("numero 316 053 057 04009").iter().any(|t| t.starts_with("SIRET:")));
    }

    #[test]
    fn secrets_typiques_d_un_agent() {
        assert!(types("cle AKIAIOSFODNN7EXAMPLE").iter().any(|t| t.starts_with("SECRET:")));
        assert!(types("token ghp_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789")
            .iter()
            .any(|t| t.starts_with("SECRET:")));
    }

    #[test]
    fn annee_ne_mord_pas_sur_un_identifiant() {
        let t = types("Dossier 2025-0042 ouvert");
        assert!(!t.contains(&"DATE:2025".to_string()),
                "l'annee ne doit pas decouper la reference");
    }

    #[test]
    fn domaine_nu_ne_casse_pas_une_adresse_electronique() {
        let t = types("ecrire a claire@exemple-metier.fr");
        assert!(t.contains(&"EMAIL:claire@exemple-metier.fr".to_string()));
        assert_eq!(t.len(), 1, "aucun URL parasite tire du domaine");
    }

    #[test]
    fn pieges_sans_detection() {
        assert!(types("La version 2.14 corrige le bug.").is_empty());
        assert!(types("Le ratio est de 2/3.").iter().all(|t| !t.starts_with("SIREN")));
    }
}

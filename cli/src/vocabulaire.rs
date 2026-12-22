//! Vocabulaire propre au deploiement : les noms que seul l'utilisateur connait
//! (sa raison sociale, ses clients, ses projets), une entree par ligne au
//! format « valeur = TYPE », type facultatif (COMPANY par defaut).
//! Port de bench/detect/vocabulaire.py.

use crate::detect::Span;
use crate::regles::regles;
use crate::texte::{self, Occupation, Plie};
use std::path::Path;

struct Entree {
    repliee: String,
    type_: String,
    exige_majuscule: bool,
}

#[derive(Default)]
pub struct Vocabulaire(Vec<Entree>);

impl Vocabulaire {
    pub fn charger(chemin: &Path) -> Result<Self, String> {
        std::fs::read_to_string(chemin)
            .map(|c| Self::lire(&c))
            .map_err(|e| format!("vocabulaire {} : {e}", chemin.display()))
    }

    pub fn lire(contenu: &str) -> Self {
        let mut entrees = Vec::new();
        for ligne in contenu.lines() {
            let ligne = ligne.split('#').next().unwrap_or("").trim();
            if ligne.is_empty() {
                continue;
            }
            let (valeur, type_) = match ligne.split_once('=') {
                Some((v, t)) => (v.trim(), t.trim().to_uppercase()),
                None => (ligne, String::new()),
            };
            if texte::longueur(valeur) < 2 {
                continue;
            }
            entrees.push(Entree {
                repliee: texte::replier(valeur),
                type_: if type_.is_empty() { "COMPANY".into() } else { type_ },
                exige_majuscule: valeur.chars().any(char::is_uppercase),
            });
        }
        // de la plus longue a la plus courte : « 5000.dev » avant « 5000 »
        entrees.sort_by_key(|e| std::cmp::Reverse(texte::longueur(&e.repliee)));
        Self(entrees)
    }

    pub fn detecter(&self, texte: &str) -> Result<Vec<Span>, String> {
        let mut spans = Vec::new();
        if self.0.is_empty() {
            return Ok(spans);
        }
        let plie = Plie::new(texte);
        let mut pris = Occupation::new(texte.len(), &[]);
        for e in &self.0 {
            for (i, j) in plie.occurrences(&e.repliee) {
                if !pris.libre(i, j)
                    || texte::avant(texte, i).is_some_and(|c| texte::alnum(c) || c == '@' || c == '.')
                {
                    continue;
                }
                match texte::a(texte, j) {
                    Some(c) if texte::alnum(c) => continue,
                    Some('.') if texte::a(texte, j + 1).is_some_and(texte::alnum) => continue,
                    _ => {}
                }
                let surface = &texte[i..j];
                if e.exige_majuscule
                    && !surface.chars().any(char::is_uppercase)
                    && !surface.chars().any(char::is_numeric)
                {
                    continue;
                }
                // « 5000 € » est un montant, pas une raison sociale
                let nombre = surface.replace(' ', "");
                if !nombre.is_empty() && nombre.chars().all(char::is_numeric) {
                    let apres: String = texte[j..].chars().take(12).collect();
                    let trouve = regles()
                        .apres_montant
                        .find(&apres)
                        .map_err(|e| e.to_string())?;
                    if trouve.is_some_and(|m| m.start() == 0) {
                        continue;
                    }
                }
                pris.occuper(i, j);
                spans.push(Span::de(texte, i, j, &e.type_));
            }
        }
        spans.sort_by_key(|s| s.debut);
        Ok(spans)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn la_plus_longue_gagne_et_un_montant_reste_un_montant() {
        let v = Vocabulaire::lire("5000 # l'agence\n5000.dev = COMPANY\nZéphyrine = PERSON\n");
        let s = v.detecter("Chez 5000.dev, ZEPHYRINE a vu 5000 € et 5000 pages.").unwrap();
        let vus: Vec<(&str, &str)> = s.iter().map(|s| (s.type_.as_str(), s.valeur.as_str())).collect();
        assert_eq!(vus, [("COMPANY", "5000.dev"), ("PERSON", "ZEPHYRINE"), ("COMPANY", "5000")]);
    }
}

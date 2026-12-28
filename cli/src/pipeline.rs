//! Port exact du detecteur « noirci » de bench/detect/run.py, celui dont les
//! chiffres sont publies : regex et sommes de controle, vocabulaire local,
//! modele, communes, puis propagation sur tout le document.
//!
//! Sans modele (absent ou en echec), tout le reste du pipeline tourne quand
//! meme : seule la proposition du modele manque.

use crate::detect::{self, Span};
use crate::ner::Ner;
use crate::texte::{self, Occupation, Points};
use crate::vocabulaire::Vocabulaire;
use crate::{communes, outils, precision, propagation};

#[derive(Default)]
pub struct Pipeline {
    pub ner: Option<Ner>,
    pub vocabulaire: Vocabulaire,
    /// renseigne quand une inference a echoue : le resultat est incomplet
    pub echec_modele: Option<String>,
}

impl Pipeline {
    pub fn detecter(&mut self, texte: &str) -> Result<Vec<Span>, String> {
        self.echec_modele = None;
        self.couches(texte)
    }

    /// Spans avec leurs positions en points de code, pour l'exterieur.
    pub fn en_points(texte: &str, mut spans: Vec<Span>) -> Vec<Span> {
        let points = Points::new(texte);
        for s in &mut spans {
            s.debut = points.de_octet(s.debut);
            s.fin = points.de_octet(s.fin);
        }
        spans
    }

    fn modele(&mut self, texte: &str) -> Vec<Span> {
        let Some(ner) = self.ner.as_mut() else { return Vec::new() };
        match ner.detecter(texte) {
            Ok(spans) => spans,
            Err(e) => {
                eprintln!("noirci : inference impossible ({e}), on continue sans le modele.");
                self.echec_modele = Some(e);
                Vec::new()
            }
        }
    }

    fn couches(&mut self, texte: &str) -> Result<Vec<Span>, String> {
        let mut spans = detect::detecter(texte)?;
        let mut occupe = Occupation::new(texte.len(), &spans);

        // le vocabulaire local passe avant le modele : c'est une connaissance
        // certaine, elle doit ancrer la propagation plutot que la subir
        let mut indices = self.vocabulaire.detecter(texte)?;
        indices.extend(self.modele(texte));
        let villes = communes::detecter(texte)?;
        for s in indices.iter().chain(&villes) {
            for morceau in decouper(texte, s, &occupe) {
                occupe.occuper(morceau.debut, morceau.fin);
                spans.push(morceau);
            }
        }

        // avant la propagation : « Avril » rendu a « Jean Avril » doit l'ancrer
        precision::preciser(texte, &mut spans, &indices)?;

        let variantes = propagation::personnes(texte, &spans)?;
        spans.extend(variantes);
        let repetees = propagation::mentions_repetees(texte, &spans);
        spans.extend(repetees);
        let listes = propagation::enumerations(texte, &spans)?;
        spans.extend(listes);
        let repetees = propagation::mentions_repetees(texte, &spans);
        spans.extend(repetees);
        Ok(trier_et_filtrer(spans))
    }
}

fn trier_et_filtrer(mut spans: Vec<Span>) -> Vec<Span> {
    spans.sort_by_key(|s| s.debut);
    outils::filtrer(spans)
}

/// Ponctuation de phrase, retiree au bord d'un morceau. Les autres symboles
/// restent : « + » d'un telephone, « $ » d'un mot de passe.
const BORDS: &str = " \t\r\n\u{a0}\u{202f}.,;:()[]{}«»\"'’“”";

/// Decoupe un span autour des zones deja occupees : le jeter en entier ferait
/// perdre la personne accolee a une adresse.
fn decouper(texte: &str, span: &Span, occupe: &Occupation) -> Vec<Span> {
    let mut morceaux = Vec::new();
    let mut depart: Option<usize> = None;
    let fin_de_span = std::iter::once(span.fin);
    let positions = texte[span.debut..span.fin]
        .char_indices()
        .map(|(i, _)| span.debut + i)
        .chain(fin_de_span);

    for i in positions {
        let libre = i < span.fin && !occupe.pris(i);
        match depart {
            None if libre => depart = Some(i),
            Some(d) if !libre => {
                let coeur = &texte[d..i];
                let s = i - coeur.trim_start_matches(|c| BORDS.contains(c)).len();
                let e = s + texte[s..i].trim_end_matches(|c| BORDS.contains(c)).len();
                if texte[s..e].chars().any(texte::alnum) {
                    morceaux.push(Span::de(texte, s, e, &span.type_));
                }
                depart = None;
            }
            _ => {}
        }
    }
    morceaux
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn un_span_qui_chevauche_est_decoupe() {
        let texte = "Jean Dupont, 87 chemin Roux";
        let adresse = Span::de(texte, 13, 27, "ADDRESS");
        let occupe = Occupation::new(texte.len(), std::slice::from_ref(&adresse));
        let morceaux = decouper(texte, &Span::de(texte, 0, 27, "PERSON"), &occupe);
        assert_eq!(morceaux.len(), 1);
        assert_eq!(morceaux[0].valeur, "Jean Dupont");
    }
}

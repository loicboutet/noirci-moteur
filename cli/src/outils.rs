//! Outils et plateformes grand public : hors perimetre de masquage. Masquer
//! « Zoom » ou « Stripe » ne protege personne et abime le texte.
//! Port de bench/detect/tools_filter.py.

use crate::detect::Span;
use crate::regles::{correspond, regles, trouver};
use crate::texte;
use std::collections::HashSet;
use std::sync::OnceLock;

const LISTE: &str = include_str!("donnees/tools_grand_public.txt");

fn normaliser(s: &str) -> String {
    texte::sans_accents(&s.to_lowercase())
        .split(|c: char| !(c.is_ascii_lowercase() || c.is_ascii_digit()))
        .filter(|m| !m.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

fn outil(valeur: &str) -> bool {
    static OUTILS: OnceLock<HashSet<String>> = OnceLock::new();
    let outils = OUTILS.get_or_init(|| {
        LISTE.lines().filter(|l| !l.trim().is_empty()).map(normaliser).collect()
    });
    let v = normaliser(valeur);
    if v.is_empty() {
        return false;
    }
    let mots: Vec<&str> = v.split(' ').collect();
    outils.contains(&v) || (mots.len() <= 2 && outils.contains(mots[0]))
}

/// « Outlook, Teams, Copilot » : une liste d'outils n'est pas un nom.
fn liste_d_outils(valeur: &str) -> bool {
    let r = regles();
    let Ok(coupes) = trouver(&r.separateur_outils, valeur) else { return false };
    let mut noms = Vec::new();
    let mut debut = 0;
    for c in coupes {
        noms.push(&valeur[debut..c.start()]);
        debut = c.end();
    }
    noms.push(&valeur[debut..]);
    noms.retain(|n| !n.trim().is_empty());
    noms.len() > 1 && noms.iter().all(|n| outil(n) || r.mots_courants.contains(&normaliser(n)))
}

/// Vrai si la valeur ne peut pas etre une donnee du type annonce : une heure
/// n'est pas une date, « HT » n'est pas un montant. Un motif qui abandonne ne
/// rejette rien : dans le doute on masque.
pub fn invraisemblable(s: &Span) -> bool {
    let r = regles();
    if let Some(m) = r.invraisemblables.get(&s.type_) {
        if correspond(m, &s.valeur).unwrap_or(false) {
            return true;
        }
    }
    match s.type_.as_str() {
        "COMPANY" => r.mots_courants.contains(&normaliser(&s.valeur)) || liste_d_outils(&s.valeur),
        "URL" => liste_d_outils(&s.valeur),
        _ => false,
    }
}

/// Retire les outils grand public et ce qui ne peut pas etre une donnee.
pub fn filtrer(mut spans: Vec<Span>) -> Vec<Span> {
    spans.retain(|s| !(s.type_ == "COMPANY" && outil(&s.valeur)) && !invraisemblable(s));
    spans
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rejete(type_: &str, valeur: &str) -> bool {
        invraisemblable(&Span::de(valeur, 0, valeur.len(), type_))
    }

    #[test]
    fn ce_qui_ne_peut_pas_etre_une_donnee() {
        for v in ["14h30", "vendredi", "11:00 AM", "00:16 - 00:36", "il y a deux ans", "cet après-midi", "24 h"] {
            assert!(rejete("DATE", v), "{v}");
        }
        for v in ["le 8", "jeudi 5", "12 mars", "2026", "30", "28 et 29", "14/12", "vendredi 25 juin à 18h30"] {
            assert!(!rejete("DATE", v), "{v}");
        }
        assert!(rejete("AMOUNT", "HT") && rejete("AMOUNT", "75 %"));
        assert!(!rejete("AMOUNT", "d’euros") && !rejete("AMOUNT", "1 000"));
        assert!(rejete("COMPANY", "API") && rejete("COMPANY", "Outlook, Teams et Copilot"));
        assert!(!rejete("COMPANY", "API Restauration") && !rejete("COMPANY", "Zoom et Atelier Morvan"));
        assert!(rejete("IPV6", "00:33:09"));
    }

    #[test]
    fn une_longue_valeur_ne_bloque_pas() {
        assert!(!rejete("DATE", &format!("{}x", "le mar ".repeat(2000))));
    }
}

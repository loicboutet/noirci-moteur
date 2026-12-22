//! Outils et plateformes grand public : hors perimetre de masquage. Masquer
//! « Zoom » ou « Stripe » ne protege personne et abime le texte.
//! Port de bench/detect/tools_filter.py.

use crate::detect::Span;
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

/// Retire les COMPANY qui sont des outils grand public.
pub fn filtrer(mut spans: Vec<Span>) -> Vec<Span> {
    spans.retain(|s| !(s.type_ == "COMPANY" && outil(&s.valeur)));
    spans
}

//! Coherence sur tout le document. Port de bench/detect/propagation.py.
//!
//! - les variantes d'une personne deja detectee (« BAUDRY », « M. Baudry »),
//!   jamais en minuscules : beaucoup de patronymes sont des mots communs ;
//! - toute autre mention d'une societe, ville ou adresse deja detectee,
//!   casse et accents replies ;
//! - dans une enumeration, les voisins d'une societe connue en sont aussi.

use crate::detect::Span;
use crate::regles::{compiler, correspond, regles, trouver};
use crate::texte::{self, Occupation, Plie};
use std::collections::{HashMap, HashSet};

fn initiale_de_mot(c: char) -> bool {
    c.is_alphanumeric() && !c.is_ascii_digit()
}

/// (prenom, nom) depuis la surface d'un span PERSON, titres exclus.
fn prenom_et_nom(valeur: &str) -> Result<(Option<&str>, Option<&str>), String> {
    let r = regles();
    let mut mots = Vec::new();
    for mot in valeur.split_whitespace() {
        if !correspond(&r.titre_seul, mot)? && mot.chars().next().is_some_and(initiale_de_mot) {
            mots.push(mot);
        }
    }
    Ok(match mots.len() {
        0 => (None, None),
        1 => (None, Some(mots[0])),
        n => (Some(mots[0]), Some(mots[n - 1])),
    })
}

fn alternatives(formes: &[String]) -> String {
    let mut echappees: Vec<String> = Vec::new();
    for f in formes {
        let e = fancy_regex::escape(f).into_owned();
        if !echappees.contains(&e) {
            echappees.push(e);
        }
    }
    echappees.sort_by_key(|e| std::cmp::Reverse(texte::longueur(e)));
    echappees.join("|")
}

fn source_variantes(prenom: Option<&str>, nom: &str) -> String {
    let nu = texte::sans_accents(nom);
    let noms = alternatives(&[nom.into(), nom.to_uppercase(), nu.clone(), nu.to_uppercase()]);
    let initiale = prenom.map_or(String::new(), |p| {
        let prenoms = alternatives(&[p.into(), p.to_uppercase()]);
        let lettre: String = p.chars().take(1).flat_map(char::to_uppercase).collect();
        format!(r"(?:(?:{prenoms})\s+|{}\.\s*)?", fancy_regex::escape(&lettre))
    });
    format!(r"(?:{}\s+)?{initiale}(?:{noms})\b", regles().titres)
}

pub fn personnes(texte: &str, spans: &[Span]) -> Result<Vec<Span>, String> {
    let mut occupe = Occupation::new(texte.len(), spans);
    let mut extra = Vec::new();
    let mut vus = HashSet::new();

    for personne in spans.iter().filter(|s| s.type_ == "PERSON") {
        let (prenom, Some(nom)) = prenom_et_nom(&personne.valeur)? else { continue };
        if texte::longueur(nom) < 3 {
            continue;
        }
        let source = source_variantes(prenom, nom);
        if !vus.insert(source.clone()) {
            continue;
        }
        for m in trouver(&compiler(&source, false)?, texte)? {
            if occupe.libre(m.start(), m.end()) {
                occupe.occuper(m.start(), m.end());
                extra.push(Span::de(texte, m.start(), m.end(), "PERSON"));
            }
        }
    }
    Ok(extra)
}

fn majuscule(s: &str) -> bool {
    s.chars().any(char::is_uppercase)
}

pub fn mentions_repetees(texte: &str, spans: &[Span]) -> Vec<Span> {
    let r = regles();
    // valeurs dans l'ordre de premiere apparition, premier type vu
    let mut valeurs: Vec<(&str, &str)> = Vec::new();
    let mut connues = HashSet::new();
    for s in spans {
        let v = s.valeur.trim();
        if r.types_repetes.contains(&s.type_)
            && texte::longueur(v) >= 4
            && !v.chars().all(char::is_numeric)
            && connues.insert(v)
        {
            valeurs.push((v, &s.type_));
        }
    }
    let mut extra = Vec::new();
    if valeurs.is_empty() {
        return extra;
    }

    let mut occupe = Occupation::new(texte.len(), spans);
    let plie = Plie::new(texte);
    for (valeur, type_) in valeurs {
        for (debut, fin) in plie.occurrences(&texte::replier(valeur)) {
            if !occupe.libre(debut, fin)
                || texte::avant(texte, debut).is_some_and(texte::alnum)
                || texte::a(texte, fin).is_some_and(texte::alnum)
            {
                continue;
            }
            let surface = &texte[debut..fin];
            if surface != valeur && !majuscule(surface) {
                continue;
            }
            occupe.occuper(debut, fin);
            extra.push(Span::de(texte, debut, fin, type_));
        }
    }
    extra
}

fn mot_commun(element: &str) -> bool {
    let base = texte::sans_accents(element).to_lowercase();
    let base = base.trim_matches(|c| ".,;:!?)".contains(c));
    regles().mots_liste.iter().any(|m| m == base)
}

/// Dans une liste d'au moins trois elements capitalises, si l'un est deja
/// une societe, les autres le sont aussi. Un element deja type autrement
/// bloque toute la liste.
pub fn enumerations(texte: &str, spans: &[Span]) -> Result<Vec<Span>, String> {
    let r = regles();
    let mut extra = Vec::new();
    if !spans.iter().any(|s| r.types_enumeration.contains(&s.type_)) {
        return Ok(extra);
    }

    let mut par_position: HashMap<usize, &str> = HashMap::new();
    for s in spans {
        for k in s.debut..s.fin {
            par_position.insert(k, &s.type_);
        }
    }

    for m in trouver(&r.liste, texte)? {
        let liste = m.as_str();
        let mut morceaux = Vec::new();
        let mut debut = 0;
        for sep in trouver(&r.separateur, liste)? {
            morceaux.push(&liste[debut..sep.start()]);
            debut = sep.end();
        }
        morceaux.push(&liste[debut..]);

        let mut elements = Vec::new();
        let mut position = m.start();
        for morceau in morceaux {
            let Some(k) = texte[position..].find(morceau) else { continue };
            let i = position + k;
            elements.push((i, i + morceau.len()));
            position = i + morceau.len();
        }
        if elements.len() < 3 {
            continue;
        }

        let vus: HashSet<&str> = elements
            .iter()
            .flat_map(|&(i, j)| (i..j).filter_map(|k| par_position.get(&k).copied()))
            .collect();
        if vus.iter().any(|t| !r.types_enumeration.iter().any(|e| e == t)) {
            continue;
        }
        let Some(type_) = vus.iter().copied().min() else { continue };

        for (i, j) in elements {
            if (i..j).any(|k| par_position.contains_key(&k)) {
                continue;
            }
            let element = &texte[i..j];
            if texte::longueur(element) < 3 || mot_commun(element) {
                continue;
            }
            for k in i..j {
                par_position.insert(k, type_);
            }
            extra.push(Span::de(texte, i, j, type_));
        }
    }
    Ok(extra)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn span(texte: &str, valeur: &str, type_: &str) -> Span {
        let i = texte.find(valeur).unwrap();
        Span::de(texte, i, i + valeur.len(), type_)
    }

    #[test]
    fn le_patronyme_en_signature_est_rattrape() {
        let texte = "Claire Baudry suit le dossier.\n\nCordialement,\nBAUDRY";
        let spans = vec![span(texte, "Claire Baudry", "PERSON")];
        let extra = personnes(texte, &spans).unwrap();
        assert_eq!(extra.len(), 1);
        assert_eq!(extra[0].valeur, "BAUDRY");
    }

    #[test]
    fn une_societe_citee_deux_fois_est_prise_deux_fois() {
        let texte = "Contrat avec Verrerie Delaunay. VERRERIE DELAUNAY confirme.";
        let spans = vec![span(texte, "Verrerie Delaunay", "COMPANY")];
        assert_eq!(mentions_repetees(texte, &spans).len(), 1);
    }

    #[test]
    fn on_ne_descend_jamais_en_minuscules() {
        let texte = "Claire Baudry ici, et baudry en minuscules la.";
        let spans = vec![span(texte, "Claire Baudry", "PERSON")];
        assert!(personnes(texte, &spans).unwrap().is_empty());
    }

    #[test]
    fn les_accents_ne_font_pas_perdre_la_trace() {
        let texte = "Hélène Fauré a signé. FAURE contresigne.";
        let spans = vec![span(texte, "Hélène Fauré", "PERSON")];
        assert_eq!(personnes(texte, &spans).unwrap().len(), 1);
    }

    #[test]
    fn les_voisins_d_une_liste_heritent() {
        let texte = "On a compare EBP, Pennylane et Sage.";
        let spans = vec![span(texte, "Sage", "COMPANY")];
        let extra = enumerations(texte, &spans).unwrap();
        let valeurs: Vec<&str> = extra.iter().map(|s| s.valeur.as_str()).collect();
        assert_eq!(valeurs, ["EBP", "Pennylane"]);
    }
}

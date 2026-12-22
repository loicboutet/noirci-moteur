//! Outils de texte qui reproduisent les methodes de chaine Python dont la
//! detection depend.
//!
//! Les positions internes sont en OCTETS (ce que manipulent les chaines
//! Rust) ; les longueurs et les fenetres de la reference sont comptees en
//! points de code, et les offsets rendus a l'exterieur aussi.

use crate::detect::Span;
use regex::Regex;
use std::sync::OnceLock;
use unicode_normalization::UnicodeNormalization;

pub fn alnum(c: char) -> bool {
    c.is_alphanumeric()
}

/// Le caractere qui precede la position `i`.
pub fn avant(texte: &str, i: usize) -> Option<char> {
    texte[..i].chars().next_back()
}

/// Le caractere qui commence a la position `i`.
pub fn a(texte: &str, i: usize) -> Option<char> {
    texte[i..].chars().next()
}

/// Les `n` points de code qui precedent la position `i`.
pub fn fenetre_avant(texte: &str, i: usize, n: usize) -> &str {
    let debut = texte[..i]
        .char_indices()
        .rev()
        .take(n)
        .last()
        .map_or(i, |(p, _)| p);
    &texte[debut..i]
}

pub fn longueur(s: &str) -> usize {
    s.chars().count()
}

fn marque(c: char) -> bool {
    static R: OnceLock<Regex> = OnceLock::new();
    let r = R.get_or_init(|| Regex::new(r"\p{Mn}").unwrap());
    !c.is_ascii() && r.is_match(c.encode_utf8(&mut [0; 4]))
}

pub fn sans_accents(s: &str) -> String {
    s.nfd().filter(|c| !marque(*c)).collect()
}

fn plier_caractere(c: char) -> char {
    if c.is_ascii() {
        return c.to_ascii_lowercase();
    }
    let base = std::iter::once(c).nfd().find(|d| !marque(*d)).unwrap_or(c);
    base.to_lowercase().next().unwrap_or(base)
}

/// Texte replie (casse et accents) qui garde un point de code pour un point
/// de code : les positions trouvees dedans valent dans l'original.
pub struct Plie {
    pub texte: String,
    /// octet de debut de chaque point de code, dans le replie puis l'original
    plies: Vec<usize>,
    origine: Vec<usize>,
}

impl Plie {
    pub fn new(s: &str) -> Self {
        let mut texte = String::with_capacity(s.len());
        let mut plies = Vec::new();
        let mut origine = Vec::new();
        for (i, c) in s.char_indices() {
            origine.push(i);
            plies.push(texte.len());
            texte.push(plier_caractere(c));
        }
        origine.push(s.len());
        plies.push(texte.len());
        Self { texte, plies, origine }
    }

    /// Occurrences (y compris chevauchantes) d'une aiguille deja repliee,
    /// en positions d'octets de l'ORIGINAL.
    pub fn occurrences(&self, aiguille: &str) -> Vec<(usize, usize)> {
        let taille = longueur(aiguille);
        let mut sortie = Vec::new();
        let mut depart = 0;
        while taille > 0 && depart <= self.texte.len() {
            let Some(k) = self.texte[depart..].find(aiguille) else { break };
            let octet = depart + k;
            let i = self.plies.partition_point(|&p| p < octet);
            sortie.push((self.origine[i], self.origine[i + taille]));
            depart = self.plies[i + 1];
        }
        sortie
    }
}

pub fn replier(s: &str) -> String {
    s.chars().map(plier_caractere).collect()
}

/// Positions d'octets deja couvertes par un span.
pub struct Occupation(Vec<bool>);

impl Occupation {
    pub fn new(taille: usize, spans: &[Span]) -> Self {
        let mut o = Self(vec![false; taille]);
        for s in spans {
            o.occuper(s.debut, s.fin);
        }
        o
    }

    pub fn libre(&self, debut: usize, fin: usize) -> bool {
        !self.0[debut..fin].iter().any(|&b| b)
    }

    pub fn occuper(&mut self, debut: usize, fin: usize) {
        self.0[debut..fin].fill(true);
    }

    pub fn pris(&self, i: usize) -> bool {
        self.0[i]
    }
}

/// Conversion octets -> points de code.
pub struct Points(Vec<usize>);

impl Points {
    pub fn new(s: &str) -> Self {
        let mut bornes: Vec<usize> = s.char_indices().map(|(i, _)| i).collect();
        bornes.push(s.len());
        Self(bornes)
    }

    pub fn de_octet(&self, octet: usize) -> usize {
        self.0.partition_point(|&p| p < octet)
    }

    pub fn octet(&self, point: usize) -> usize {
        self.0[point]
    }
}

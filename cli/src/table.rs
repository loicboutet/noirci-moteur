//! Table de correspondance et remplacement.
//!
//! La coherence est le point delicat : « Claire Baudry » en premiere ligne
//! et « BAUDRY » dans la signature doivent recevoir le MEME jeton, sinon la
//! restauration rend un texte incoherent et le modele, lui, croit avoir
//! affaire a deux personnes.

use crate::detect::Span;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use unicode_normalization::UnicodeNormalization;

#[derive(Debug, Default, Serialize, Deserialize)]
pub struct Table {
    /// jeton -> valeur reelle
    pub jetons: BTreeMap<String, String>,
    /// cle normalisee -> jeton, pour que deux ecritures d'une meme valeur
    /// partagent le meme jeton. Etat de travail : on ne l'ecrit pas dans le
    /// fichier, `unmask` n'a besoin que des jetons et une table lisible vaut
    /// mieux qu'une table exhaustive.
    #[serde(skip)]
    cles: BTreeMap<String, String>,
    #[serde(skip)]
    compteurs: BTreeMap<String, u32>,
}

fn sans_accents(s: &str) -> String {
    s.nfd().filter(|c| !is_combining(*c)).collect()
}

fn is_combining(c: char) -> bool {
    matches!(c as u32, 0x0300..=0x036F)
}

impl Table {
    pub fn new() -> Self {
        Self::default()
    }

    /// Cle de coherence. Pour les personnes on ne retient que le patronyme,
    /// titres et initiales exclus : « M. Baudry », « Claire Baudry » et
    /// « BAUDRY » convergent.
    fn cle(type_: &str, valeur: &str) -> String {
        let v = valeur.trim();
        if type_ == "PERSON" {
            let mots: Vec<&str> = v
                .split_whitespace()
                .filter(|m| {
                    !matches!(
                        m.trim_end_matches('.'),
                        "M" | "Mme" | "Mlle" | "Me" | "Dr" | "Monsieur" | "Madame"
                    ) && m.chars().count() > 2
                })
                .collect();
            let nom = mots.last().copied().unwrap_or(v);
            return format!("PERSON:{}", sans_accents(nom).to_lowercase());
        }
        // Un article en tete ne fait pas une autre societe : « la Verrerie
        // Delaunay » et « La Verrerie Delaunay » doivent partager le jeton,
        // sinon le modele croit avoir affaire a deux entreprises et la
        // restauration rend un texte incoherent.
        let mut mots: Vec<&str> = v.split_whitespace().collect();
        if mots.len() > 1
            && matches!(
                mots[0].to_lowercase().as_str(),
                "le" | "la" | "les" | "l'" | "du" | "de" | "des"
            )
        {
            mots.remove(0);
        }
        format!("{type_}:{}", sans_accents(&mots.join(" ")).to_lowercase())
    }

    /// Retrouve les cles de coherence et les compteurs d'une table relue : le
    /// fichier ne porte que les jetons, et un dossier s'enrichit fichier apres
    /// fichier.
    pub fn reconstruire(&mut self) {
        let mut ordre: Vec<(String, u32, String)> = self
            .jetons
            .keys()
            .filter_map(|j| {
                let (type_, n) = j.rsplit_once('_')?;
                Some((type_.to_string(), n.parse().ok()?, j.clone()))
            })
            .collect();
        ordre.sort();
        for (type_, n, jeton) in ordre {
            let cle = Self::cle(&type_, &self.jetons[&jeton]);
            self.cles.entry(cle).or_insert(jeton);
            let compteur = self.compteurs.entry(type_).or_insert(0);
            *compteur = (*compteur).max(n);
        }
    }

    pub fn jeton_pour(&mut self, type_: &str, valeur: &str) -> String {
        let cle = Self::cle(type_, valeur);
        if let Some(jeton) = self.cles.get(&cle) {
            return jeton.clone();
        }
        let n = self.compteurs.entry(type_.to_string()).or_insert(0);
        *n += 1;
        let jeton = format!("{type_}_{n}");
        self.cles.insert(cle, jeton.clone());
        self.jetons.insert(jeton.clone(), valeur.to_string());
        jeton
    }
}

pub struct Masquage {
    pub texte: String,
    pub table: Table,
}

pub fn masquer(texte: &str, spans: &[Span], mut table: Table) -> Masquage {
    let mut sortie = String::with_capacity(texte.len());
    let mut position = 0;
    for span in spans {
        if span.debut < position {
            continue;
        }
        sortie.push_str(&texte[position..span.debut]);
        sortie.push_str(&table.jeton_pour(&span.type_, &span.valeur));
        position = span.fin;
    }
    sortie.push_str(&texte[position..]);
    Masquage {
        texte: sortie,
        table,
    }
}

#[derive(Debug, Serialize)]
pub struct Rapport {
    pub texte: String,
    pub restaures: usize,
    /// jetons presents dans le texte mais absents de la table : le modele
    /// en a invente. Le signaler vaut mieux que rendre un texte a moitie
    /// restaure en silence.
    pub jetons_inconnus: Vec<String>,
    pub jetons_inutilises: Vec<String>,
}

/// Restaure en tolerant ce que font vraiment les modeles : gras markdown,
/// backticks, casse changee.
pub fn restaurer(texte: &str, table: &Table) -> Rapport {
    let mut jetons: Vec<&String> = table.jetons.keys().collect();
    jetons.sort_by_key(|j| std::cmp::Reverse(j.len()));

    let mut sortie = texte.to_string();
    let mut vus: Vec<String> = Vec::new();
    for jeton in &jetons {
        let valeur = &table.jetons[*jeton];
        let mut remplace = false;
        for habillage in ["**", "__", "`", "*", ""] {
            let motif = format!("{habillage}{jeton}{habillage}");
            if sortie.contains(&motif) {
                sortie = sortie.replace(&motif, valeur);
                remplace = true;
            }
        }
        if remplace {
            vus.push((*jeton).clone());
        }
    }

    let restant = regex::Regex::new(r"\b[A-Z][A-Z_]*_\d+\b").unwrap();
    let mut inconnus: Vec<String> = restant
        .find_iter(&sortie)
        .map(|m| m.as_str().to_string())
        .collect();
    inconnus.sort();
    inconnus.dedup();

    let inutilises: Vec<String> = table
        .jetons
        .keys()
        .filter(|j| !vus.contains(j))
        .cloned()
        .collect();

    Rapport {
        texte: sortie,
        restaures: vus.len(),
        jetons_inconnus: inconnus,
        jetons_inutilises: inutilises,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::detect;

    #[test]
    fn aller_retour_rend_le_texte_d_origine() {
        let texte = "Ecrire a c.baudry@exemple-metier.fr ou au 06 12 34 56 78.";
        let m = masquer(texte, &detect::detecter(texte).unwrap(), Table::new());
        assert!(!m.texte.contains("c.baudry@exemple-metier.fr"));
        assert!(!m.texte.contains("06 12 34 56 78"));
        let r = restaurer(&m.texte, &m.table);
        assert_eq!(r.texte, texte, "l'aller-retour doit rendre le texte a l'identique");
        assert!(r.jetons_inconnus.is_empty());
    }

    /// Pourquoi le modele n'est pas un luxe.
    ///
    /// La couche deterministe SEULE ne voit pas un nom de personne ecrit en
    /// clair : aucun motif ni aucune somme de controle ne peut distinguer
    /// « Claire Baudry » de « Bonjour Madame ». C'est exactement le trou que
    /// le modele ONNX vient combler, et ce test existe pour que la raison
    /// d'etre du modele reste explicite dans le code.
    ///
    /// Avec --sans-modele, le binaire se comporte comme ici : il protege les
    /// secrets et les identifiants, pas les noms, et il le dit.
    #[test]
    fn la_couche_deterministe_seule_ne_voit_pas_un_nom() {
        let texte = "Claire Baudry suit le dossier.";
        let m = masquer(texte, &detect::detecter(texte).unwrap(), Table::new());
        assert!(m.texte.contains("Claire Baudry"));
    }

    #[test]
    fn une_table_relue_continue_la_numerotation() {
        let mut t = Table::new();
        t.jeton_pour("PERSON", "Claire Baudry");
        let mut relue = Table::new();
        relue.jetons = t.jetons.clone();
        relue.reconstruire();
        assert_eq!(relue.jeton_pour("PERSON", "BAUDRY"), "PERSON_1");
        assert_eq!(relue.jeton_pour("PERSON", "Sophie Marchand"), "PERSON_2");
    }

    #[test]
    fn un_article_en_tete_ne_fait_pas_une_autre_societe() {
        let mut t = Table::new();
        let a = t.jeton_pour("COMPANY", "Verrerie Delaunay");
        let b = t.jeton_pour("COMPANY", "La Verrerie Delaunay");
        let c = t.jeton_pour("COMPANY", "la Verrerie Delaunay");
        assert_eq!(a, b);
        assert_eq!(a, c);
    }

    #[test]
    fn deux_ecritures_d_un_meme_nom_partagent_le_jeton() {
        let mut t = Table::new();
        let a = t.jeton_pour("PERSON", "Claire Baudry");
        let b = t.jeton_pour("PERSON", "BAUDRY");
        let c = t.jeton_pour("PERSON", "Mme Baudry");
        assert_eq!(a, b);
        assert_eq!(a, c);
    }

    #[test]
    fn restaure_a_travers_le_gras_markdown() {
        let mut t = Table::new();
        let jeton = t.jeton_pour("PERSON", "Claire Baudry");
        let r = restaurer(&format!("Bonjour **{jeton}**."), &t);
        assert_eq!(r.texte, "Bonjour Claire Baudry.");
    }

    #[test]
    fn un_jeton_invente_est_signale_pas_devine() {
        let mut t = Table::new();
        t.jeton_pour("PERSON", "Claire Baudry");
        let r = restaurer("Copie a PERSON_9.", &t);
        assert_eq!(r.jetons_inconnus, vec!["PERSON_9"]);
        assert!(r.texte.contains("PERSON_9"));
    }
}

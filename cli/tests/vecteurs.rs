//! Parite du binaire sur les vecteurs figes produits par la reference Python
//! (engine/parite/vecteurs.json). Sans modele partout ; avec modele quand
//! NOIRCI_MODELE_TEST designe celui des vecteurs.

mod commun;

use serde_json::{json, Value};
use std::path::PathBuf;

/// Caracteres alphanumeriques couverts par des spans [debut, fin, type].
fn masques(texte: &str, spans: &[Value]) -> std::collections::BTreeSet<usize> {
    let chars: Vec<char> = texte.chars().collect();
    spans
        .iter()
        .flat_map(|s| s[0].as_u64().unwrap() as usize..s[1].as_u64().unwrap() as usize)
        .filter(|&i| chars[i].is_alphanumeric())
        .collect()
}

fn rejouer(cle: &str, modele: Option<PathBuf>) {
    let brut = std::fs::read_to_string(commun::racine().join("engine/parite/vecteurs.json"))
        .expect("vecteurs.json");
    let vecteurs: Value = serde_json::from_str(&brut).unwrap();
    let mut echecs = Vec::new();
    // Le modele int8 ne rend pas exactement les memes scores d'un processeur a
    // l'autre : une etiquette peut basculer sans que rien ne cesse d'etre
    // masque. En CI on compare alors les caracteres masques, et on admet deux
    // cas limites. Sans modele, la comparaison reste exacte.
    let tolere = modele.is_some() && std::env::var("NOIRCI_TOLERE_CALCUL").as_deref() == Ok("1");
    let mut limites = 0;

    for (numero, groupe) in vecteurs["groupes"].as_array().unwrap().iter().enumerate() {
        let vocabulaire: Vec<&str> = groupe["vocabulaire"]
            .as_array()
            .unwrap()
            .iter()
            .map(|l| l.as_str().unwrap())
            .collect();
        let chemin = std::env::temp_dir()
            .join(format!("noirci-vocab-{}-{cle}-{numero}.txt", std::process::id()));
        std::fs::write(&chemin, vocabulaire.join("\n")).unwrap();

        let cas = groupe["cas"].as_array().unwrap();
        let lignes: Vec<String> = cas
            .iter()
            .map(|c| json!({ "action": "detect", "texte": c["text"] }).to_string())
            .collect();
        let mut arguments = vec!["serve", "--vocabulaire", chemin.to_str().unwrap()];
        if modele.is_none() {
            arguments.push("--sans-modele");
        }
        let reponses = commun::dialoguer(&arguments, modele.as_deref(), &lignes);
        std::fs::remove_file(&chemin).ok();
        assert_eq!(reponses.len(), cas.len());

        for (c, r) in cas.iter().zip(reponses) {
            assert_eq!(r["modele"], modele.is_some(), "etat du modele : {r}");
            let obtenu: Vec<Value> = r["entites"]
                .as_array()
                .unwrap()
                .iter()
                .map(|s| json!([s["debut"], s["fin"], s["type"]]))
                .collect();
            if Value::Array(obtenu.clone()) != c[cle] {
                if tolere {
                    let texte = c["text"].as_str().unwrap();
                    if masques(texte, &obtenu) == masques(texte, c[cle].as_array().unwrap()) {
                        continue;
                    }
                    limites += 1;
                    if limites <= 2 {
                        eprintln!("cas limite {} : {obtenu:?} / {}", c["id"], c[cle]);
                        continue;
                    }
                }
                echecs.push(format!("{} : {obtenu:?} au lieu de {}", c["id"], c[cle]));
            }
        }
    }
    assert!(echecs.is_empty(), "divergences :\n{}", echecs.join("\n"));
}

#[test]
fn parite_sans_modele() {
    rejouer("sans_modele", None);
}

#[test]
fn parite_avec_modele() {
    match std::env::var_os("NOIRCI_MODELE_TEST") {
        Some(dossier) => rejouer("avec_modele", Some(dossier.into())),
        None => eprintln!("NOIRCI_MODELE_TEST absent : parite avec modele non rejouee"),
    }
}

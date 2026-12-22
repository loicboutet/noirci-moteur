//! Lancer le binaire et lui parler ligne par ligne.

use serde_json::Value;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

#[allow(dead_code)] // seuls les vecteurs s'en servent
pub fn racine() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("..")
}

/// Envoie des lignes JSON au binaire, rend ses reponses JSON.
pub fn dialoguer(arguments: &[&str], modele: Option<&Path>, lignes: &[String]) -> Vec<Value> {
    let mut enfant = Command::new(env!("CARGO_BIN_EXE_noirci"))
        .args(arguments)
        // sans modele, on pointe vers un dossier vide : le test ne doit pas
        // dependre de ce qui traine sur le poste
        .env("NOIRCI_MODELE", modele.unwrap_or(Path::new("aucun-modele")))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .expect("lancement du binaire");
    let mut entree = enfant.stdin.take().unwrap();
    let tout = lignes.join("\n") + "\n";
    let ecrivain = std::thread::spawn(move || entree.write_all(tout.as_bytes()));
    let sortie = enfant.wait_with_output().expect("sortie du binaire");
    ecrivain.join().unwrap().expect("ecriture vers le binaire");
    assert!(sortie.status.success(), "le binaire a echoue");
    String::from_utf8(sortie.stdout)
        .expect("sortie UTF-8")
        .lines()
        .map(|l| serde_json::from_str(l).expect("reponse JSON"))
        .collect()
}

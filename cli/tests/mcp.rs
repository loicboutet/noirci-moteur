//! Protocole MCP, et surtout la promesse : aucune valeur en clair ne revient
//! dans les reponses.

mod commun;

use serde_json::{json, Value};
use std::path::PathBuf;

const CLAIR: &str = "Écrire à claire@exemple-metier.fr, 06 12 34 56 78, IBAN FR7682113815635002643542726.";
const VALEURS: [&str; 3] = [
    "claire@exemple-metier.fr",
    "06 12 34 56 78",
    "FR7682113815635002643542726",
];

/// Un dossier de travail et un dossier de tables, propres au test.
struct Bac {
    base: PathBuf,
}

impl Bac {
    fn new(nom: &str) -> Self {
        let base = std::env::temp_dir().join(format!("noirci-mcp-{}-{nom}", std::process::id()));
        let _ = std::fs::remove_dir_all(&base);
        std::fs::create_dir_all(base.join("docs")).unwrap();
        std::fs::write(base.join("docs/lettre.txt"), CLAIR).unwrap();
        std::fs::write(base.join("secret.txt"), "hors racine").unwrap();
        Self { base }
    }

    fn chemin(&self, relatif: &str) -> String {
        self.base.join(relatif).to_string_lossy().into_owned()
    }

    fn serveur(&self, options: &[&str], requetes: &[Value]) -> Vec<Value> {
        let racine = self.chemin("docs");
        let tables = self.chemin("tables");
        let mut arguments = vec!["mcp", "--racine", &racine, "--tables", &tables];
        arguments.extend_from_slice(options);
        let lignes: Vec<String> = requetes.iter().map(Value::to_string).collect();
        commun::dialoguer(&arguments, None, &lignes)
    }
}

impl Drop for Bac {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.base);
    }
}

fn appel(id: u32, outil: &str, arguments: Value) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "method": "tools/call",
            "params": { "name": outil, "arguments": arguments } })
}

#[test]
fn initialisation_et_liste_des_outils() {
    let bac = Bac::new("init");
    let r = bac.serveur(
        &["--sans-modele"],
        &[
            json!({ "jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": { "protocolVersion": "2025-06-18", "capabilities": {} } }),
            json!({ "jsonrpc": "2.0", "method": "notifications/initialized" }),
            json!({ "jsonrpc": "2.0", "id": 2, "method": "tools/list" }),
            json!({ "jsonrpc": "2.0", "id": 3, "method": "ping" }),
            json!({ "jsonrpc": "2.0", "id": 4, "method": "resources/list" }),
        ],
    );
    assert_eq!(r.len(), 4, "la notification n'attend pas de reponse");
    assert_eq!(r[0]["result"]["protocolVersion"], "2025-06-18");
    assert_eq!(r[0]["result"]["serverInfo"]["name"], "noirci");
    let outils = r[1]["result"]["tools"].as_array().unwrap();
    let noms: Vec<&str> = outils.iter().map(|o| o["name"].as_str().unwrap()).collect();
    assert_eq!(noms, ["anonymiser_fichier", "restaurer_vers_fichier"]);
    for outil in outils {
        let champs = outil["inputSchema"]["properties"].as_object().unwrap();
        assert!(champs.keys().all(|c| c.starts_with("chemin") || c == "dossier"),
                "aucun outil ne prend de texte : {champs:?}");
    }
    assert_eq!(r[2]["result"], json!({}));
    assert_eq!(r[3]["error"]["code"], -32601);
}

#[test]
fn aller_retour_sans_jamais_rendre_le_clair() {
    let bac = Bac::new("retour");
    let r = bac.serveur(
        &["--sans-modele"],
        &[appel(1, "anonymiser_fichier",
                json!({ "chemin": bac.chemin("docs/lettre.txt"), "dossier": "affaire-7" }))],
    );
    assert_eq!(r[0]["result"]["isError"], false);
    let masque = r[0]["result"]["content"][0]["text"].as_str().unwrap().to_string();
    for valeur in VALEURS {
        assert!(!r[0].to_string().contains(valeur), "valeur en clair dans la reponse");
    }
    assert!(masque.contains("EMAIL_1") && masque.contains("IBAN_1"), "{masque}");

    // le modele ecrit sa reponse avec les jetons, on la restaure sur disque
    std::fs::write(bac.base.join("docs/reponse.txt"), &masque).unwrap();
    let restaurer = appel(2, "restaurer_vers_fichier", json!({
        "chemin_jetonise": bac.chemin("docs/reponse.txt"),
        "chemin_sortie": bac.chemin("docs/final.txt"),
        "dossier": "affaire-7" }));
    let r = bac.serveur(&["--sans-modele"], &[restaurer.clone(), restaurer]);
    assert_eq!(r[0]["result"]["isError"], false);
    for valeur in VALEURS {
        assert!(!r[0].to_string().contains(valeur));
    }
    assert_eq!(std::fs::read_to_string(bac.base.join("docs/final.txt")).unwrap(), CLAIR);
    assert_eq!(r[1]["result"]["isError"], true, "on n'ecrase pas un fichier");

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        for fichier in ["docs/final.txt", "tables/affaire-7.json"] {
            let mode = std::fs::metadata(bac.base.join(fichier)).unwrap().permissions().mode();
            assert_eq!(mode & 0o777, 0o600, "{fichier}");
        }
    }
}

#[test]
fn refus_hors_des_dossiers_autorises() {
    let bac = Bac::new("refus");
    let r = bac.serveur(
        &["--sans-modele"],
        &[
            appel(1, "anonymiser_fichier", json!({ "chemin": bac.chemin("secret.txt") })),
            appel(2, "anonymiser_fichier", json!({ "chemin": bac.chemin("docs/../secret.txt") })),
            appel(3, "anonymiser_fichier",
                  json!({ "chemin": bac.chemin("docs/lettre.txt"), "dossier": "../evasion" })),
            appel(4, "lire_fichier", json!({})),
        ],
    );
    for reponse in &r[..3] {
        assert_eq!(reponse["result"]["isError"], true, "{reponse}");
        assert!(!reponse.to_string().contains("hors racine\""));
    }
    assert_eq!(r[3]["error"]["code"], -32602);
}

#[test]
fn sans_modele_et_sans_l_avoir_demande_on_refuse() {
    let bac = Bac::new("modele");
    let r = bac.serveur(
        &[],
        &[appel(1, "anonymiser_fichier", json!({ "chemin": bac.chemin("docs/lettre.txt") }))],
    );
    assert_eq!(r[0]["result"]["isError"], true);
    assert!(!r[0].to_string().contains(VALEURS[0]));
}

#[cfg(unix)]
#[test]
fn la_table_de_mask_est_privee_meme_si_elle_existait() {
    use std::io::Write;
    use std::os::unix::fs::PermissionsExt;
    use std::process::{Command, Stdio};

    let bac = Bac::new("table");
    let table = bac.base.join("t.json");
    std::fs::write(&table, "ancien contenu bien plus long que la nouvelle table".repeat(50)).unwrap();
    std::fs::set_permissions(&table, std::fs::Permissions::from_mode(0o644)).unwrap();

    let mut enfant = Command::new(env!("CARGO_BIN_EXE_noirci"))
        .args(["mask", "--sans-modele", "--table", table.to_str().unwrap()])
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .spawn()
        .unwrap();
    enfant.stdin.take().unwrap().write_all(CLAIR.as_bytes()).unwrap();
    assert!(enfant.wait().unwrap().success());

    assert_eq!(std::fs::metadata(&table).unwrap().permissions().mode() & 0o777, 0o600);
    let relue: Value = serde_json::from_str(&std::fs::read_to_string(&table).unwrap()).unwrap();
    assert_eq!(relue["jetons"]["EMAIL_1"], VALEURS[0]);
}

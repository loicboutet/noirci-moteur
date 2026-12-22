//! Ecriture des fichiers qui portent des donnees personnelles (tables de
//! correspondance, documents restaures) : lisibles par leur seul
//! proprietaire. Sous Windows, ce sont les droits du dossier qui s'appliquent.

use std::fs::{File, OpenOptions};
use std::io::{self, Write};
use std::path::Path;

fn options() -> OpenOptions {
    let mut o = OpenOptions::new();
    o.write(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut o, 0o600);
    o
}

/// Referme les droits d'un fichier qui existait deja, AVANT d'y ecrire.
fn restreindre(fichier: &File) -> io::Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        // /dev/null ou un tube ne sont pas a nous
        if fichier.metadata()?.is_file() {
            fichier.set_permissions(std::fs::Permissions::from_mode(0o600))?;
        }
    }
    let _ = fichier;
    Ok(())
}

pub fn ecrire(chemin: &Path, contenu: &[u8]) -> io::Result<()> {
    let mut fichier = options().create(true).truncate(false).open(chemin)?;
    restreindre(&fichier)?;
    if fichier.metadata()?.is_file() {
        fichier.set_len(0)?;
    }
    fichier.write_all(contenu)
}

/// Refuse d'ecraser un fichier existant.
pub fn creer(chemin: &Path, contenu: &[u8]) -> io::Result<()> {
    options().create_new(true).open(chemin)?.write_all(contenu)
}

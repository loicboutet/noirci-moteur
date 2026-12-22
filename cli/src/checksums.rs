//! Sommes de controle des identifiants francais.
//!
//! Un identifiant dont la cle est valide decide seul : aucun modele n'est
//! consulte, aucun contexte n'est exige. C'est ce qui met IBAN, SIRET, NIR
//! et TVA a zero pour cent de fuite dans les mesures.

fn chiffres(valeur: &str) -> String {
    valeur.chars().filter(|c| c.is_ascii_digit()).collect()
}

/// Luhn, utilise par SIREN, SIRET et les cartes bancaires.
pub fn luhn(valeur: &str) -> bool {
    let d = chiffres(valeur);
    if d.is_empty() {
        return false;
    }
    let somme: u32 = d
        .chars()
        .rev()
        .enumerate()
        .map(|(i, c)| {
            let n = c.to_digit(10).unwrap();
            if i % 2 == 1 {
                if n * 2 > 9 {
                    n * 2 - 9
                } else {
                    n * 2
                }
            } else {
                n
            }
        })
        .sum();
    somme % 10 == 0
}

pub fn siren(valeur: &str) -> bool {
    let d = chiffres(valeur);
    d.len() == 9 && luhn(&d)
}

pub fn siret(valeur: &str) -> bool {
    let d = chiffres(valeur);
    d.len() == 14 && luhn(&d)
}

pub fn carte(valeur: &str) -> bool {
    let d = chiffres(valeur);
    (13..=19).contains(&d.len()) && luhn(&d)
}

/// TVA francaise : la cle doit valoir (12 + 3 * (SIREN mod 97)) mod 97.
pub fn tva_fr(valeur: &str) -> bool {
    let d = chiffres(valeur);
    if d.len() != 11 {
        return false;
    }
    let cle: u64 = d[0..2].parse().unwrap_or(999);
    let corps: u64 = match d[2..].parse() {
        Ok(v) => v,
        Err(_) => return false,
    };
    siren(&d[2..]) && cle == (12 + 3 * (corps % 97)) % 97
}

/// NIR : cle de controle sur 97, avec le cas particulier de la Corse ou
/// le departement 2A/2B est converti avant le calcul.
pub fn nir(valeur: &str) -> bool {
    let brut: String = valeur
        .chars()
        .filter(|c| c.is_ascii_alphanumeric())
        .collect::<String>()
        .to_uppercase();
    if brut.len() != 15 {
        return false;
    }
    let (corps, cle) = brut.split_at(13);
    let cle: u64 = match cle.parse() {
        Ok(v) => v,
        Err(_) => return false,
    };
    let corps = corps.replace("2A", "19").replace("2B", "18");
    let n: u64 = match corps.parse() {
        Ok(v) => v,
        Err(_) => return false,
    };
    cle == 97 - (n % 97)
}

/// IBAN : modulo 97 sur la chaine reordonnee, calcule par morceaux pour
/// tenir dans un entier.
pub fn iban(valeur: &str) -> bool {
    let brut: String = valeur
        .chars()
        .filter(|c| c.is_ascii_alphanumeric())
        .collect::<String>()
        .to_uppercase();
    if brut.len() < 15 || brut.len() > 34 {
        return false;
    }
    let (tete, reste) = brut.split_at(4);
    let reordonne = format!("{reste}{tete}");

    let mut modulo: u64 = 0;
    for c in reordonne.chars() {
        let morceau = if c.is_ascii_digit() {
            c.to_digit(10).unwrap() as u64
        } else if c.is_ascii_uppercase() {
            (c as u64) - ('A' as u64) + 10
        } else {
            return false;
        };
        modulo = if morceau > 9 {
            (modulo * 100 + morceau) % 97
        } else {
            (modulo * 10 + morceau) % 97
        };
    }
    modulo == 1
}

pub fn ip(valeur: &str) -> bool {
    let parts: Vec<&str> = valeur.split('.').collect();
    parts.len() == 4
        && parts
            .iter()
            .all(|p| !p.is_empty() && p.len() <= 3 && p.parse::<u16>().map_or(false, |n| n <= 255))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn valeurs_valides_acceptees() {
        assert!(siret("316 053 057 04008"));
        assert!(siren("504 622 184"));
        assert!(tva_fr("FR18 889076394"));
        assert!(nir("1 28 11 82 597 971 66"));
        assert!(iban("FR7682113815635002643542726"));
        assert!(carte("5103 4346 0513 9498"));
        assert!(ip("192.168.1.254"));
    }

    #[test]
    fn un_chiffre_change_invalide_la_cle() {
        assert!(!siret("316 053 057 04009"));
        assert!(!iban("FR7682113815635002643542727"));
        assert!(!nir("1 28 11 82 597 971 67"));
        assert!(!ip("192.168.1.256"));
    }
}

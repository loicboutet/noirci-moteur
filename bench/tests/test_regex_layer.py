import random

from bench.detect.regex_layer import detect
from bench.pii import checksums as ck

rng = random.Random(99)


def _types(text):
    return [(e["type"], e["value"]) for e in detect(text)]


def test_iban_compact_et_espace():
    iban = ck.gen_iban_fr(rng)
    spaced = " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))
    for surface in (iban, spaced):
        found = detect(f"Virement sur le compte {surface} avant le 5.")
        assert [e["type"] for e in found] == ["IBAN"]
        assert found[0]["value"] == surface


def test_iban_checksum_invalide_rejete():
    iban = ck.gen_iban_fr(rng)
    bad = iban[:4] + str((int(iban[4]) + 1) % 10) + iban[5:]
    assert detect(f"compte {bad} ici") == []


def test_nir_valide_et_corse():
    for _ in range(20):
        nir = ck.gen_nir(rng)
        found = _types(f"NIR : {nir}.")
        assert ("NIR", nir) in found, nir


def test_siret_gagne_sur_siren():
    siret = ck.gen_siret(rng)
    found = _types(f"immatriculée sous le SIRET {siret} à Lyon")
    assert [t for t, _ in found] == ["SIRET"]


def test_siren_seul():
    siren = ck.gen_siren(rng)
    assert ("SIREN", siren) in _types(f"SIREN {siren}, au capital de 1000 euros")


def test_neuf_chiffres_non_luhn_ignores():
    s = ck.gen_siren(rng)
    bad = str((int(s[0]) + 1) % 10) + s[1:]
    assert _types(f"référence {bad} du dossier") == []


def test_tva_fr():
    tva = ck.gen_tva_fr(rng)
    assert ("TVA", tva) in _types(f"TVA intracommunautaire {tva}.")


def test_carte_bancaire_groupee():
    card = ck.gen_carte_bancaire(rng)
    spaced = " ".join(card[i:i + 4] for i in range(0, 16, 4))
    assert ("CARD", spaced) in _types(f"paiement par carte {spaced} refusé")


def test_phone_formats_forts_sans_contexte():
    for surface in ("+33 6 12 34 56 78", "06 12 34 56 78", "06.12.34.56.78"):
        assert ("PHONE", surface) in _types(f"Réunion demain. {surface}. Merci."), surface


def test_phone_compact_exige_contexte():
    assert _types("la référence 0612345678 est traitée") == []
    assert ("PHONE", "0612345678") in _types("joignable au 0612345678 le soir")


def test_rg_exige_contexte():
    assert _types("le ratio 23/01234 est bon") == []
    assert ("RG", "23/01234") in _types("enrôlée sous le n° RG 23/01234 au fond")


def test_cadastre_et_plaque():
    t = _types("le bien cadastré section AB n° 123, véhicule BX-243-FV")
    assert ("CADASTRE", "section AB n° 123") in t
    assert ("PLATE", "BX-243-FV") in t


def test_email_et_ip():
    t = _types("écrire à jean.dupont@orange.fr depuis 192.168.1.24 svp")
    assert ("EMAIL", "jean.dupont@orange.fr") in t
    assert ("IP", "192.168.1.24") in t
    assert _types("version 999.999.999.999 du firmware") == []


def test_pas_de_card_dans_un_iban():
    iban = ck.gen_iban_fr(rng)
    spaced = " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))
    found = _types(f"IBAN {spaced} enregistré")
    assert [t for t, _ in found] == ["IBAN"]


def test_ocr_normalize_recupere_iban_bruite():
    from bench.detect.regex_layer import ocr_normalize

    iban = ck.gen_iban_fr(rng)
    assert "0" in iban[4:], "cas de test : il faut un zero a corrompre"
    noised = iban[:4] + iban[4:].replace("0", "O", 1)
    found = detect(f"virement sur {noised} merci")
    assert [e["type"] for e in found] == ["IBAN"]
    # le span reporte est la surface d'origine (bruitee), pas la corrigee
    assert found[0]["value"] == noised
    assert ocr_normalize(noised) == iban


def test_ocr_normalize_ne_touche_pas_les_mots():
    from bench.detect.regex_layer import ocr_normalize

    text = "Olivier Blanc signe le contrat SOS Informatique."
    assert ocr_normalize(text) == text


def test_adresses_fr():
    cases = [
        "33, rue de Labbé", "7, avenue Luce Marchal", "41, chemin de Lecomte",
        "82, boulevard Aubry", "4, rue Rémy",
    ]
    for addr in cases:
        found = _types(f"demeurant {addr} à Lyon")
        assert ("ADDRESS", addr) in found, (addr, found)


def test_adresse_ne_deborde_pas_sur_la_phrase():
    found = detect("La rue de la République est très calme le soir.")
    for e in found:
        assert "est" not in e["value"].split(), e


def test_company_formats_reels():
    t = _types("Le loyer est versé à l'agence RIBEIRO chaque mois.")
    assert ("COMPANY", "RIBEIRO") in t
    t = _types("Facture émise par HOARAU.FR le mois dernier.")
    # un domaine nu est une URL depuis le 31/07 ; masque dans les deux cas
    assert ("URL", "HOARAU.FR") in t
    t = _types("À la requête de PASCAL BOULANGER S.A.S. il est signifié...")
    assert any(v == "PASCAL BOULANGER S.A.S." for ty, v in t if ty == "COMPANY"), t
    t = _types("Arnaud, société par actions simplifiée au capital de 5000 €.")
    assert ("COMPANY", "Arnaud") in t


def test_company_ne_masque_pas_les_mots_cles():
    t = _types("La société est enregistrée : SIREN 123456789 invalide.")
    assert not any(v == "SIREN" for _, v in t)


def test_adresses_formats_reels():
    for addr, ctx in [("6 Grande Rue", "bien sis"), ("22 Camus", "fuite d'eau au"),
                      ("28 Résidence Les Garcia", "Elle habite")]:
        found = _types(f"{ctx} {addr}, c'est noté.")
        assert any(ty == "ADDRESS" and addr in v for ty, v in found), (addr, found)


def test_gazetteer_communes():
    from bench.detect.gazetteer import detect as gaz

    t = ("Le tribunal de Saint-Quentin et la commune de Baron. "
         "M. Baron habite à Paris. Jean Aubin est né à Aubin, 59170 Croix.")
    found = [(e["type"], e["value"]) for e in gaz(t)]
    for v in ("Saint-Quentin", "Baron", "Paris", "Aubin", "Croix"):
        assert ("CITY", v) in found, (v, found)
    # un seul Baron (la commune), pas le patronyme
    assert sum(1 for _, v in found if v == "Baron") == 1


def test_rg_contextes_juridiques_larges():
    for ctx in ("transmis au tribunal d'instance", "jugement", "Tribunal compétent"):
        found = _types(f"Le dossier {ctx} 26/54091 est en cours.")
        assert ("RG", "26/54091") in found, ctx
    assert _types("le taux 26/54091 est stable") == []


def test_vote_de_typage():
    from bench.detect.typing_vote import resolve

    # le fine-tune dit PERSON, le generaliste dit COMPANY sur le meme span :
    # sur COMPANY le generaliste est moins fiable que noirci... mais ici
    # c'est noirci qui se trompe en PERSON (priorite 50) vs generic COMPANY (40)
    cands = [
        {"start": 0, "end": 10, "type": "PERSON", "value": "Dupont SAS", "source": "noirci"},
        {"start": 0, "end": 10, "type": "COMPANY", "value": "Dupont SAS", "source": "regex"},
    ]
    out = resolve(cands)
    assert len(out) == 1 and out[0]["type"] == "COMPANY"  # regex prioritaire

    # generaliste PERSON (80) bat noirci CITY (40)
    cands = [
        {"start": 0, "end": 5, "type": "CITY", "value": "Roux", "source": "noirci"},
        {"start": 0, "end": 5, "type": "PERSON", "value": "Roux", "source": "generic"},
    ]
    assert resolve(cands)[0]["type"] == "PERSON"


def test_types_techniques():
    t = ("mot de passe : Tr0ub4dor&3 et token=ghp_ABCdefGHIjklMNOpqrSTUvwxYZ01234\n"
         "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64) AppleWebKit/537.36\n"
         "MAC 3C:22:FB:8A:1E:44 IPv6 2001:0db8:85a3:0000:0000:8a2e:0370:7334\n"
         "Le salarié a 45 ans. Compte n° 12345678901.")
    found = {(e["type"], e["value"]) for e in detect(t)}
    types = {t_ for t_, _ in found}
    for expected in ("SECRET", "USERAGENT", "MAC", "IPV6", "AGE", "ACCOUNT"):
        assert expected in types, (expected, types)
    # le mot-cle declencheur n'est pas masque, seule la valeur l'est
    assert ("SECRET", "Tr0ub4dor&3") in found
    # pas de faux positif sur du texte courant
    assert not [e for e in detect("Il a plu 45 mm hier, la reunion dure 2 h.")
                if e["type"] in ("AGE", "SECRET", "ACCOUNT")]


def test_adresse_sans_faux_positifs():
    assert ("ADDRESS", "Batiment confirme") not in _types("La societe Vermeulin Batiment confirme.")
    assert ("ADDRESS", "Bâtiment C") in _types("Livrer au Bâtiment C, merci.")
    assert ("ADDRESS", "résidence Belair") in _types("Elle vit à la résidence Belair.")


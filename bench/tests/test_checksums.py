import random

from bench.pii import checksums as ck

rng = random.Random(1234)


def test_siren_siret_valides():
    for _ in range(200):
        siren = ck.gen_siren(rng)
        assert ck.siren_valid(siren), siren
        siret = ck.gen_siret(rng, siren)
        assert ck.siret_valid(siret), siret
        assert siret.startswith(siren)


def test_siren_mutation_detectee():
    siren = ck.gen_siren(rng)
    bad = str((int(siren[0]) + 1) % 10) + siren[1:]
    assert not ck.siren_valid(bad)


def test_nir_valide_dont_corse():
    corse = 0
    for _ in range(500):
        nir = ck.gen_nir(rng)
        assert ck.nir_valid(nir), nir
        if "A" in nir or "B" in nir:
            corse += 1
    assert corse > 0, "le generateur doit produire des NIR corses"


def test_nir_connu():
    # exemple classique : 1 55 05 12 314 456, cle 71 -> invalide si cle fausse
    nir13 = "1550512314456"
    key = ck.nir_key(nir13)
    assert ck.nir_valid(nir13 + f"{key:02d}")
    assert not ck.nir_valid(nir13 + f"{(key + 1) % 97:02d}")


def test_iban_fr_valide():
    for _ in range(200):
        iban = ck.gen_iban_fr(rng)
        assert len(iban) == 27
        assert ck.iban_valid(iban), iban
    assert ck.iban_valid("FR14 2004 1010 0505 0001 3M02 606")  # exemple officiel
    assert not ck.iban_valid("FR15 2004 1010 0505 0001 3M02 606")


def test_tva_fr_valide():
    for _ in range(100):
        tva = ck.gen_tva_fr(rng)
        assert ck.tva_fr_valid(tva), tva


def test_carte_luhn():
    for _ in range(100):
        card = ck.gen_carte_bancaire(rng)
        assert len(card) == 16
        assert ck.luhn_valid(card), card

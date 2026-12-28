"""Ce qui reste en clair par defaut est seulement une date ou un montant ordinaire."""
import pytest

from bench.detect.precision import preciser


def _type(texte, valeur, etype="DATE", indices=()):
    def span(v, t):
        a = texte.index(v)
        return {"start": a, "end": a + len(v), "type": t, "value": v}
    return preciser(texte, [span(valeur, etype)], [span(v, t) for v, t in indices])[0]["type"]


@pytest.mark.parametrize("texte", [
    "Claire Baudry, née le 12/03/1975", "M. Morel, né à Lyon (69) le 12/03/1975",
    "né à Lyon 3e, le 12/03/1975", "née à St. Denis le 12/03/1975", "Né(e) le : 12/03/1975",
    "nee le 12/03/1975", "ne le 12/03/1975", "NÉ LE 12/03/1975", "Date de naissance\n12/03/1975",
    "DDN 12/03/1975", "born in Lyon on 12/03/1975", "Date of birth: 12/03/1975",
])
def test_date_de_naissance_par_le_contexte(texte):
    assert _type(texte, "12/03/1975") == "DATE_BIRTH"


@pytest.mark.parametrize("texte", [
    "Il ne viendra pas le 12/03/2026", "à négocier le 12/03/2026", "Facture du 12/03/2026",
    "né en 1975, a signé le bail le 12/03/2026", "Elle est née. Rendez-vous le 12/03/2026",
])
def test_date_ordinaire(texte):
    assert _type(texte, "12/03/2026") == "DATE"


def test_une_date_dans_un_nom_de_voie():
    assert _type("12 rue du 8 mai 1945", "8 mai 1945") == "ADDRESS"
    assert _type("la mise en place du 8 mai 1945", "8 mai 1945") == "DATE"


def test_le_modele_reconnait_une_naissance_que_les_motifs_datent():
    assert _type("Morel (12/03/1975)", "12/03/1975", indices=[("/03/1975", "DATE_BIRTH")]) == "DATE_BIRTH"


def test_un_nom_qui_contient_un_mois_reste_un_nom():
    assert _type("Merci à Jean Avril", "Avril", indices=[("Jean Avril", "PERSON")]) == "PERSON"
    assert _type("Le devis de Atelier 1975", "1975", indices=[("Atelier 1975", "COMPANY")]) == "COMPANY"


def test_un_type_que_le_filtre_rejetterait_est_ignore():
    # « Planning » est un mot courant : devenu COMPANY, le span disparaitrait
    assert _type("Planning", "Planning", indices=[("Planning", "COMPANY")]) == "DATE"


def test_la_meme_valeur_ailleurs_est_la_meme_donnee():
    texte = "née le 12/03/1975. Dossier 12/03/1975"
    a, b = 7, texte.rindex("12/03/1975")
    spans = [{"start": i, "end": i + 10, "type": "DATE", "value": "12/03/1975"} for i in (a, b)]
    assert [s["type"] for s in preciser(texte, spans, [])] == ["DATE_BIRTH", "DATE_BIRTH"]


@pytest.mark.parametrize("valeur,attendu", [
    ("12 345 678", "REF"), ("4 500", "AMOUNT"), ("1 200 000", "AMOUNT"), ("12 345 678 €", "AMOUNT")])
def test_un_long_numero_sans_devise_n_est_pas_un_prix(valeur, attendu):
    assert _type(f"Réf {valeur}", valeur, "AMOUNT") == attendu

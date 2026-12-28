"""Un pays seul sort de la reference ; l'adresse qui le precede y reste."""
from bench.harness.perimetre import sans_pays


def _doc(texte, valeur, etype):
    a = texte.index(valeur)
    return {"id": "x", "text": texte, "entities": [
        {"start": a, "end": a + len(valeur), "type": etype, "value": valeur}]}


def test_pays_seul_retire():
    assert sans_pays(_doc("Livré en France hier", "France", "CITY"))["entities"] == []


def test_adresse_gardee_sans_son_pays():
    d = sans_pays(_doc("Au 12 rue de la Paix, 75002 Paris, France.", "12 rue de la Paix, 75002 Paris, France", "street_address"))
    assert d["entities"][0]["value"] == "12 rue de la Paix, 75002 Paris"


def test_ville_intacte():
    for ville in ("Paris", "Aix-en-Provence", "Luxembourg", "Neuilly-en-France"):
        assert sans_pays(_doc(f"À {ville} demain", ville, "CITY"))["entities"][0]["value"] == ville


def test_personne_jamais_touchee():
    assert sans_pays(_doc("Merci France", "France", "PERSON"))["entities"]

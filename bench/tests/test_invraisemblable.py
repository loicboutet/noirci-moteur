"""Ce qui ne peut pas etre une donnee ne se masque pas (retour du 23/12/2026)."""
import pytest

from bench.detect.regex_layer import detect
from bench.detect.tools_filter import invraisemblable


def rejete(etype, valeur):
    return invraisemblable({"type": etype, "value": valeur})


@pytest.mark.parametrize("etype,valeur", [
    ("DATE", "14h30"), ("DATE", "vendredi"), ("DATE", "11:00 AM"), ("DATE", "00:16 - 00:36"),
    ("DATE", "il y a deux ans"), ("DATE", "cet après-midi"), ("DATE", "24 h"),
    ("AMOUNT", "HT"), ("AMOUNT", "/mois"), ("AMOUNT", "75 %"), ("AMOUNT", "20 à 200 salariés"),
    ("COMPANY", "API"), ("COMPANY", "Outlook, Teams et Copilot"), ("URL", "zip"),
    ("DATE", "T1"), ("DATE", "Mois 1-2"), ("DATE", "at 03:00 PM"), ("DATE", "début"),
    ("CITY", "France"), ("CITY", "la Belgique"), ("CITY", "Cameroun, Togo et Bénin"), ("ADDRESS", "États-Unis"),
    ("IPV6", "00:33:09"), ("EMAIL", "image001.png@01D8C864.EE3BF060"),
])
def test_sort(etype, valeur):
    assert rejete(etype, valeur)


@pytest.mark.parametrize("etype,valeur", [
    ("DATE", "le 8"), ("DATE", "jeudi 5"), ("DATE", "12 mars"), ("DATE", "2026"), ("DATE", "30"),
    ("DATE", "fin juin"), ("DATE", "T1 2024"), ("DATE", "28 et 29"),
    ("CITY", "Lyon, France"), ("CITY", "Aix-en-Provence"), ("CITY", "Luxembourg"), ("CITY", "Malicorne"), ("DATE", "14/12"), ("DATE", "vendredi 25 juin à 18h30"),
    ("AMOUNT", "1 000"), ("AMOUNT", "d’euros"), ("AMOUNT", "50 €"),
    ("COMPANY", "API Restauration"), ("COMPANY", "Zoom et Atelier Morvan"),
    ("URL", "exemple.fr"), ("PERSON", "Claude"), ("EMAIL", "image@exemple.fr"),
])
def test_reste_masque(etype, valeur):
    assert not rejete(etype, valeur)


def valeurs(texte, etype):
    return [s["value"] for s in detect(texte) if s["type"] == etype]


def test_devise_jamais_dans_un_mot():
    assert valeurs("Docteur Xavier Perrot, secteur 1, valeur 10", "AMOUNT") == []
    assert valeurs("budget EUR 250 puis CHF 49.-", "AMOUNT") == ["EUR 250", "CHF 49.-"]


def test_minutage_n_est_pas_une_ipv6():
    assert valeurs("00:33:09 Bonjour", "IPV6") == []
    assert valeurs("2001:db8::8a2e:370:7334", "IPV6") == ["2001:db8::8a2e:370:7334"]
    assert valeurs("2001:0db8:85a3:0000:0000:8a2e:0370:7334", "IPV6")


def test_mise_en_place():
    assert valeurs("La mise en place depuis mardi 27 continue", "ADDRESS") == []
    assert valeurs("rendez-vous place Bellecour 12", "ADDRESS") == ["place Bellecour 12"]


@pytest.mark.parametrize("texte", [
    "la route est encore longue pour les 95 autres", "support 24/7 du module", "le build 14.0.3560",
    "passage à la version 4.2 du module", "norme ISO 9001:2015", "le lot 2 du projet", "8 millions de tonnes",
    "10 ans d'expérience", "le token est disponible", "le cabinet valide. OK pour nous",
])
def test_motifs_ne_prennent_plus(texte):
    assert detect(texte) == []


@pytest.mark.parametrize("texte,valeur", [
    ("Rue Galilée 4, Lausanne", "Rue Galilée 4"), ("fuite d'eau au 22 Camus", "22 Camus"),
    ("rendez-vous le 12.07", "12.07"), ("budget de 3 millions", "3 millions"),
    ("mot de passe : azertyuiop", "azertyuiop"), ("mot de passe est Zorg12", "Zorg12"),
    ("la société VERDALIS", "VERDALIS"), ("bâtiment B", "bâtiment B"), ("âge : Jean a 45 ans", "45 ans"),
])
def test_motifs_prennent_toujours(texte, valeur):
    assert valeur in [s["value"] for s in detect(texte)]

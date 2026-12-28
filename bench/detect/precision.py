"""Le vrai type des dates et des montants.

Depuis le 28/12/2026, les dates et les montants restent en clair par defaut
sur le site et dans l'extension (TYPES_EN_CLAIR). Leur type decide donc de ce
qui part. Or la couche motifs passe en premier et type DATE tout ce qui a la
forme d'une date : une date de naissance, ou le nom de « Jean Avril ». Ce
module rend a ces spans le type que dit le modele, le vocabulaire local ou le
texte juste avant. Il ne retire jamais rien.
"""

import re

from bench.detect.tools_filter import filtrer

# laisses en clair par defaut au masquage ; la detection, elle, les rend
# toujours. DATE_BIRTH n'en fait pas partie.
TYPES_EN_CLAIR = ("AMOUNT", "DATE")

FENETRE_NAISSANCE = 70
# Lu dans le texte qui precede une date. En cas de doute on masque : « la
# societe est nee le 12 mars 2019 » sort en date de naissance, sans dommage.
# Entre « né » et la date, un lieu (« à Lyon 3e (69) ») mais pas une autre
# date : « né en 1975, a signé le 3 avril 2024 » n'en a qu'une.
_LIEU = r"(?:[^.;!?\d]|\bSte?\.|\(\d[\dAB]{1,4}\)|\b\d{5}\b|\b\d(?:er|e|[èe]me)?\b|\b\d\d(?:e|[èe]me)\b)"
NAISSANCE = re.compile(
    rf"(?:\bn(?:é|ee)e?s?(?:\(e\)|[.·]e)?(?:\s{_LIEU}{{0,45}})?\s*:?\s*"
    r"|\bne\s+(?:le|en)\s+"          # « né » sans son accent
    rf"|\bnaissance\b{_LIEU}{{0,25}}"
    r"|\b(?:ddn|dob)\b[^.;!?\d]{0,5}"
    r"|\bborn\b[^.;!?\d]{0,40}"
    r"|\bbirth\b[^.;!?\d]{0,12})$", re.IGNORECASE)

# « 12 rue du 8 mai 1945 » : le nom d'une voie, mais pas « mise en place du »
VOIE = re.compile(
    r"\b(?:rue|avenue|av\.|boulevard|bd|(?<!en )place|square|all[ée]e|quai|cours|impasse|chemin|pont|stade)"
    r"\s+(?:du\s+|de\s+la\s+|des\s+|de\s+|d['’]\s*)?$", re.IGNORECASE)
# huit chiffres ou plus sans devise : un numero de dossier, pas un prix
NUMERO = re.compile(r"^\d(?:[ .\u00a0\u202f]?\d){7,}$")


def preciser(text: str, spans: list[dict], indices: list[dict]) -> list[dict]:
    """`indices` : ce que proposent le vocabulaire local et le modele, avant
    decoupage. Rend les spans, types corriges."""
    corriges = {}
    for s in spans:
        if s["type"] not in TYPES_EN_CLAIR:
            continue
        etype = _type_precis(text, s, indices)
        if etype:
            s["type"] = etype
            corriges.setdefault(s["value"], etype)
    # la meme valeur ailleurs dans le document est la meme donnee
    for s in spans:
        if s["type"] in TYPES_EN_CLAIR and s["value"] in corriges:
            s["type"] = corriges[s["value"]]
    return spans


def _type_precis(text, s, indices):
    for i in indices:
        if i["type"] in TYPES_EN_CLAIR:
            continue
        if i["type"] == "DATE_BIRTH":
            if s["type"] == "DATE" and i["start"] < s["end"] and s["start"] < i["end"]:
                return "DATE_BIRTH"
        elif i["start"] <= s["start"] and s["end"] <= i["end"]:
            # un type que le filtre final rejetterait ferait perdre le span
            if filtrer([{**s, "type": i["type"]}]):
                return i["type"]
    if s["type"] == "AMOUNT" and NUMERO.search(s["value"]):
        return "REF"
    if s["type"] == "DATE":
        avant = text[max(0, s["start"] - FENETRE_NAISSANCE):s["start"]]
        if NAISSANCE.search(avant):
            return "DATE_BIRTH"
        if VOIE.search(avant):
            return "ADDRESS"
    return None

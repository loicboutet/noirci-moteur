"""Perimetre commun des mesures : un pays ou une region seuls n'identifient personne.

Les jeux tiers n'ont pas tous cette regle : WikiNER compte « France » comme un
lieu, Gretel attend « 12 rue de la Paix, 75002 Paris, France » d'un bloc.
Depuis la v16, Noirci laisse les pays en clair. On les retire donc de la
REFERENCE, pour tous les detecteurs mesures, et on le dit a cote des chiffres.
"""
import re

from bench.detect.tools_filter import _LIEU_VAGUE, _PAYS

_LIEUX = {"CITY", "ADDRESS", "street_address", "private_address", "address"}
_QUEUE = re.compile(rf"(?:\s*[,;(\n]\s*|\s+[–-]\s+)(?:{_PAYS})[\s).]*$", re.IGNORECASE)


def sans_pays(doc: dict) -> dict:
    gardees = []
    for e in doc["entities"]:
        if e["type"] in _LIEUX:
            v = doc["text"][e["start"]:e["end"]]
            if _LIEU_VAGUE.match(v):
                continue
            m = _QUEUE.search(v)
            if m and m.start() > 2:
                e = {**e, "end": e["start"] + m.start(), "value": v[:m.start()]}
        gardees.append(e)
    return {**doc, "entities": gardees}

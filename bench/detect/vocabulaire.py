"""Vocabulaire propre au deploiement : les noms que seul l'utilisateur connait.

Constat sur la correspondance reelle (analyse du 31/07) : un tiers des
societes non protegees etaient le nom de l'agence elle-meme, ecrit « 5000 »,
« 5000.dev », « 5000 Dev » et « 5000dev » selon les phrases. Aucun modele
statistique n'apprendra qu'un nombre a quatre chiffres est une raison
sociale, et il ne devrait pas : c'est une connaissance locale, pas une
regularite de la langue.

D'ou cette couche. Chaque installation declare ses propres entites (sa
raison sociale, ses clients, ses noms de projets internes) dans un fichier
texte, une par ligne, au format `valeur = TYPE`. Le type est facultatif et
vaut COMPANY par defaut.

    5000.dev = COMPANY
    5000 Dev
    Verdalis = COMPANY
    Ferrand-Lemoine = PERSON

Le match replie casse et accents mais exige une majuscule quand l'entree en
porte une, pour ne pas masquer un homographe en minuscules. Les entrees
sont essayees de la plus longue a la plus courte, donc « 5000.dev » gagne
sur « 5000 » et le jeton reste coherent.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

_APRES_MONTANT = re.compile(r"\s*(?:€|EUR\b|euros?\b|HT\b|TTC\b|k€|%)")

FICHIER = Path(__file__).resolve().parents[2] / "data" / "vocabulaire.txt"


def _fold(s: str) -> str:
    """Repli casse + accents a longueur constante (offsets preserves)."""
    out = []
    for ch in s:
        d = unicodedata.normalize("NFD", ch)
        base = "".join(c for c in d if unicodedata.category(c) != "Mn")
        out.append((base[0] if base else ch).lower())
    return "".join(out)


@lru_cache(maxsize=4)
def charger(chemin: str | None = None) -> list[tuple[str, str, str]]:
    """(replie, type, surface d'origine), du plus long au plus court."""
    p = Path(chemin) if chemin else FICHIER
    if not p.exists():
        return []
    entrees = []
    for ligne in p.read_text(encoding="utf-8").splitlines():
        ligne = ligne.split("#", 1)[0].strip()
        if not ligne:
            continue
        if "=" in ligne:
            valeur, _, etype = ligne.partition("=")
            valeur, etype = valeur.strip(), etype.strip().upper()
        else:
            valeur, etype = ligne, "COMPANY"
        if len(valeur) < 2:
            continue
        entrees.append((_fold(valeur), etype or "COMPANY", valeur))
    return sorted(entrees, key=lambda e: -len(e[0]))


def detect(text: str, chemin: str | None = None) -> list[dict]:
    entrees = charger(chemin)
    if not entrees:
        return []
    replie = _fold(text)
    pris = set()
    spans = []
    for aiguille, etype, origine in entrees:
        exige_maj = any(c.isupper() for c in origine)
        depart = 0
        while True:
            i = replie.find(aiguille, depart)
            if i < 0:
                break
            depart = i + 1
            j = i + len(aiguille)
            if pris & set(range(i, j)):
                continue
            if i > 0 and (text[i - 1].isalnum() or text[i - 1] in "@."):
                continue
            if j < len(text) and (text[j].isalnum() or
                                  (text[j] == "." and j + 1 < len(text)
                                   and text[j + 1].isalnum())):
                continue
            surface = text[i:j]
            if exige_maj and not any(c.isupper() for c in surface) \
                    and not any(c.isdigit() for c in surface):
                continue
            # une entree purement numerique ("5000") suivie d'une devise ou
            # d'une unite est un montant, pas une raison sociale
            if surface.replace(" ", "").isdigit() and \
                    _APRES_MONTANT.match(text[j:j + 12]):
                continue
            pris |= set(range(i, j))
            spans.append({"start": i, "end": j, "type": etype,
                          "value": surface})
    return sorted(spans, key=lambda s: s["start"])

"""Jeu d'eval reel n°1 : annonces BODACC (open data, licence ouverte).

Les annonces commerciales sont publiques par la loi (registre du commerce).
On recupere les champs STRUCTURES de l'API opendatasoft et on reconstruit le
texte de l'annonce au format officiel : les valeurs sont reelles (vraies
societes, vrais gerants, vraies adresses, vrais SIREN qui passent Luhn), et
le gold est exact par construction (offsets suivis pendant l'assemblage).

Statut : "réel (valeurs) / reconstruit (mise en forme)". Complementaire des
documents rediges main (handwritten.py) et d'une future annotation de textes
bruts. On ne garde que les enregistrements dont tous les champs sont propres
(parse strict, sinon skip) : biais de selection assume et documente.

Usage :
    python -m bench.real.bodacc --n 60 --out data/bench_real_bodacc.jsonl
"""

import argparse
import json
import re
import urllib.parse
import urllib.request

API = ("https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/"
       "catalog/datasets/annonces-commerciales/records")

_ROLE_RE = re.compile(
    r"(Gérant|Co-gérant|Président|Présidente|Directeur général|Directrice générale|Liquidateur|Administrateur|Associé gérant|Gérante)\s*:\s*"
    r"([A-Za-zÀ-ÿ' -]+,\s*[A-Za-zÀ-ÿ' -]+?)\s*(?:\.|$)")


def _fetch(where: str, limit: int, offset: int = 0) -> list[dict]:
    qs = urllib.parse.urlencode(
        {"limit": limit, "offset": offset, "where": where,
         "order_by": "dateparution desc"})
    with urllib.request.urlopen(f"{API}?{qs}", timeout=30) as r:
        return json.load(r)["results"]


class _Builder:
    """Assemble un texte en enregistrant les spans des morceaux etiquetes."""

    def __init__(self):
        self.parts: list[str] = []
        self.pos = 0
        self.entities: list[dict] = []

    def add(self, text: str, etype: str | None = None):
        if etype and text:
            self.entities.append({"start": self.pos, "end": self.pos + len(text),
                                  "type": etype, "value": text})
        self.parts.append(text)
        self.pos += len(text)

    def done(self) -> dict:
        return {"text": "".join(self.parts), "entities": self.entities}


def _fr_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def build_segment(rec: dict) -> dict | None:
    try:
        personnes = json.loads(rec["listepersonnes"])["personne"]
    except (KeyError, TypeError, json.JSONDecodeError):
        return None
    if isinstance(personnes, list):
        personnes = personnes[0]
    adr = personnes.get("adresseSiegeSocial") or {}
    capital = personnes.get("capital") or {}
    denom = personnes.get("denomination")
    forme = personnes.get("formeJuridique")
    admin = personnes.get("administration") or ""
    siren = (rec.get("registre") or [None])[0]
    ville_siege = adr.get("ville")
    voie = " ".join(filter(None, [adr.get("numeroVoie"), adr.get("typeVoie"),
                                  adr.get("nomVoie")]))
    if not all([denom, forme, siren, ville_siege, voie, rec.get("dateparution"),
                rec.get("tribunal")]):
        return None

    persons = _ROLE_RE.findall(admin)

    b = _Builder()
    b.add("BODACC — Annonce n° ")
    b.add(str(rec["numeroannonce"]))
    b.add(" du ")
    b.add(_fr_date(rec["dateparution"]), "DATE")
    b.add(". ")
    tribunal = rec["tribunal"].strip()
    # prefixe glouton : on veut le DERNIER "de" ("Tribunal de Commerce de X")
    m = re.search(r"^.*(?:\bDE\b|\bD'|\bDU\b|\bDES\b)\s*([A-ZÀ-ÿŒœ][\wÀ-ÿŒœ' -]*?)\s*$",
                  tribunal, re.IGNORECASE)
    if m:
        b.add(tribunal[:m.start(1)])
        b.add(m.group(1), "CITY")  # la ville du greffe est une vraie mention
    else:
        b.add(tribunal)
    b.add(". Immatriculation au RCS. Dénomination : ")
    b.add(denom, "COMPANY")
    b.add(". Forme : ")
    b.add(forme)
    if capital.get("montantCapital"):
        b.add(". Capital : ")
        b.add(f"{capital['montantCapital']} {capital.get('devise', 'EUR')}",
              "AMOUNT")
    b.add(". Siège social : ")
    b.add(voie, "ADDRESS")
    b.add(", ")
    if adr.get("codePostal"):
        b.add(adr["codePostal"], "ADDRESS")  # le CP fait partie de l'adresse
        b.add(" ")
    b.add(ville_siege, "CITY")
    b.add(". RCS ")
    b.add(siren, "SIREN")
    for role, name in persons:
        b.add(f". {role} : ")
        b.add(name.strip(), "PERSON")
    b.add(".")
    seg = b.done()
    seg["source"] = rec.get("url_complete", "")
    return seg


def collect(n: int) -> list[dict]:
    segments = []
    offset = 0
    while len(segments) < n and offset < 600:
        batch = _fetch('familleavis_lib="Créations" AND registre IS NOT NULL',
                       limit=100, offset=offset)
        if not batch:
            break
        offset += len(batch)
        for rec in batch:
            seg = build_segment(rec)
            if seg is None:
                continue
            seg = {"id": f"bodacc-{rec['id']}", "domain": "bodacc-reel",
                   "noise": False, **seg}
            segments.append(seg)
            if len(segments) >= n:
                break
    return segments


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--out", default="data/bench_real_bodacc.jsonl")
    args = ap.parse_args()

    segments = collect(args.n)
    with open(args.out, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write(json.dumps(seg, ensure_ascii=False) + "\n")
    n_ent = sum(len(s["entities"]) for s in segments)
    n_pers = sum(1 for s in segments for e in s["entities"] if e["type"] == "PERSON")
    print(f"{len(segments)} annonces, {n_ent} entites dont {n_pers} PERSON -> {args.out}")


if __name__ == "__main__":
    main()

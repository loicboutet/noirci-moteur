"""Substitution de valeurs : prose REELLE, valeurs INOFFENSIVES.

Probleme : on veut entrainer sur la prose authentique de vrais documents
(le seul endroit ou les societes sont citees « en desordre »), mais on ne
peut pas entrainer — et encore moins publier — un modele sur des donnees
clients : risque de memorisation.

Solution : garder le TEXTE, remplacer chaque entite annotee par une autre
valeur REELLE du meme type, tiree de nos pools publics (BODACC, INSEE) ou
de nos generateurs a checksum. Les offsets sont recalcules pendant la
substitution, donc le gold reste exact. Le resultat est publiable : la
structure vient du reel, aucune valeur client ne subsiste.

Coherence : une meme valeur d'origine recoit toujours le meme remplacant
dans un document (sinon le modele apprend l'incoherence), et les variantes
de personnes suivent le meme patronyme de remplacement.

Usage :
    python -m bench.real.substitute --in data/private/annotated.jsonl \
        --out data/corpus_prose_reelle.jsonl
"""

import argparse
import json
import random
import re
import unicodedata

from bench.pii.real_factory import RealValuesFactory


def _norm_person(value: str) -> str:
    v = re.sub(r"^(?:M\.|Mme|Mlle|Me|Dr|Monsieur|Madame)\s+", "", value.strip())
    toks = [t for t in v.split() if not re.fullmatch(r"[A-Z]\.", t)]
    last = toks[-1] if toks else v
    d = unicodedata.normalize("NFD", last)
    return "".join(c for c in d if unicodedata.category(c) != "Mn").lower()


class Substituter:
    """Remplace les valeurs en gardant la forme de surface (casse, initiale,
    titre) pour ne pas casser les patterns que le modele doit apprendre."""

    def __init__(self, seed: int = 0, blocklist: set | None = None):
        self.factory = RealValuesFactory(seed=seed)
        self.rng = random.Random(seed)
        # valeurs presentes dans les documents d'origine : interdites au
        # tirage, sinon une collision les fait « survivre » a la substitution
        self.blocklist = {v.lower() for v in (blocklist or set())}

    def _fake_url(self):
        host = self.factory.company().lower()
        host = re.sub(r"[^a-z0-9]+", "-", host).strip("-")[:22] or "exemple"
        tld = self.rng.choice(["fr", "com", "eu"])
        path = self.rng.choice(["", "/contact", "/services", "/actualites",
                                f"/doc/{self.rng.randint(1000, 99999)}"])
        return f"https://www.{host}.{tld}{path}"

    def _fake_secret(self):
        alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        return "".join(self.rng.choice(alpha) for _ in range(self.rng.randint(16, 40)))

    def _new_value(self, etype: str):
        f = self.factory
        return {
            "URL": self._fake_url,
            "SECRET": self._fake_secret,
            "AGE": lambda: f"{self.rng.randint(19, 66)} ans",
            "MAC": lambda: ":".join(f"{self.rng.randint(0, 255):02X}" for _ in range(6)),
            "IPV6": lambda: ":".join(f"{self.rng.randint(0, 65535):04x}" for _ in range(8)),
            "USERAGENT": lambda: f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) build/{self.rng.randint(100, 999)}",
            "ACCOUNT": lambda: str(self.rng.randint(10**8, 10**11)),
        }.get(etype, lambda: None)() or {
            "PERSON": lambda: f.person(),
            "COMPANY": f.company, "ADDRESS": f.address, "CITY": f.city,
            "EMAIL": f.email, "PHONE": f.phone, "DATE": f.date,
            "DATE_BIRTH": f.date_birth, "IBAN": f.iban, "NIR": f.nir,
            "SIREN": f.siren, "SIRET": f.siret, "TVA": f.tva, "CARD": f.card,
            "PLATE": f.plate, "RG": f.rg, "CADASTRE": f.cadastre, "IP": f.ip,
            "AMOUNT": f.amount, "REF": f.ref,
        }.get(etype, lambda: None)()

    def _person_surface(self, person, original: str) -> str:
        """Reproduit la forme de surface de l'original avec le nouveau nom."""
        o = original.strip()
        m = re.match(r"^(M\.|Mme|Mlle|Me|Dr|Monsieur|Madame)\s+", o)
        title = m.group(1) + " " if m else ""
        body = o[len(title):] if title else o
        if body.isupper():
            return title + person.last.upper()
        if re.fullmatch(r"[A-Z]\.\s*\S+", body):
            return f"{title}{person.first[0]}. {person.last}"
        if " " not in body:
            return title + person.last
        return f"{title}{person.first} {person.last}"

    def substitute(self, doc: dict) -> dict:
        text = doc["text"]
        # fusion des spans chevauchants (le plus long gagne) : un span saute
        # resterait EN CLAIR dans le corpus final
        raw = sorted(doc["entities"], key=lambda e: (e["start"], -(e["end"] - e["start"])))
        ents, last_end = [], -1
        for e in raw:
            if e["start"] >= last_end:
                ents.append(e)
                last_end = e["end"]
        mapping: dict[tuple, object] = {}
        out, new_ents, pos, shift = [], [], 0, 0

        for e in ents:
            if e["start"] < pos:
                continue
            etype = e["type"]
            if etype == "PERSON":
                key = ("PERSON", _norm_person(e["value"]))
                if key not in mapping:
                    person = None
                    for _ in range(12):
                        cand = self._new_value("PERSON")
                        if cand and cand.full.lower() not in self.blocklist \
                                and cand.last.lower() not in self.blocklist \
                                and cand.first.lower() not in self.blocklist:
                            person = cand
                            break
                    mapping[key] = person or self._new_value("PERSON")
                person = mapping[key]
                new_val = self._person_surface(person, e["value"]) if person else e["value"]
            else:
                key = (etype, re.sub(r"\s+", " ", e["value"].strip().lower()))
                if key not in mapping:
                    v = None
                    for _ in range(12):  # ni l'original, ni une valeur du corpus
                        cand = self._new_value(etype)
                        c = str(cand).lower() if cand else ""
                        if cand and c != e["value"].strip().lower() \
                                and c not in self.blocklist:
                            v = cand
                            break
                    mapping[key] = v if v else f"{etype}_{len(mapping)}"
                new_val = str(mapping[key])

            out.append(text[pos:e["start"]])
            start = e["start"] + shift
            out.append(new_val)
            new_ents.append({"start": start, "end": start + len(new_val),
                             "type": etype, "value": new_val})
            shift += len(new_val) - (e["end"] - e["start"])
            pos = e["end"]

        out.append(text[pos:])
        new_text = "".join(out)
        for e in new_ents:  # verification stricte des offsets
            assert new_text[e["start"]:e["end"]] == e["value"], (e, new_text[:80])
        return {"id": doc["id"] + "-sub", "domain": "prose-reelle",
                "noise": False, "text": new_text, "entities": new_ents}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--copies", type=int, default=3,
                    help="variantes de valeurs par document reel")
    args = ap.parse_args()

    docs = [json.loads(l) for l in open(args.src, encoding="utf-8")]
    n = 0
    with open(args.out, "w", encoding="utf-8") as f:
        block = {e["value"].strip() for d in docs for e in d.get("entities", [])}
        for c in range(args.copies):
            sub = Substituter(seed=100 + c, blocklist=block)
            for d in docs:
                if not d.get("entities"):
                    continue
                row = sub.substitute(d)
                row["id"] = f"{row['id']}{c}"
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                n += 1
    print(f"{n} documents a prose reelle et valeurs substituees -> {args.out}")


if __name__ == "__main__":
    main()

"""Moisson de VRAIES valeurs (BODACC open data) pour l'eval anti-contamination.

Probleme (2026-07-28) : train et eval synthetiques partagent les listes
finies de Faker — un fine-tune peut memoriser le vocabulaire des noms au
lieu d'apprendre la reconnaissance en contexte. Ce module constitue des
pools de valeurs reelles (personnes, denominations, adresses, villes,
SIREN) jamais presentes dans le corpus d'entrainement.

Usage :
    python -m bench.real.harvest --n 600 --out data/real_values_pool.json
"""

import argparse
import json
import re

from bench.real.bodacc import _ROLE_RE, _fetch


def harvest(n_annonces: int) -> dict:
    pools = {"persons": [], "companies": [], "addresses": [],
             "cities": [], "sirens": []}
    seen = {k: set() for k in pools}
    offset = 0
    while offset < n_annonces:
        where = ('familleavis_lib="Créations" AND registre IS NOT NULL'
                 if offset % 200 == 0 else
                 'familleavis_lib="Immatriculations" AND registre IS NOT NULL')
        batch = _fetch(where, limit=100, offset=offset // 2)
        if not batch:
            break
        offset += len(batch)
        for rec in batch:
            try:
                p = json.loads(rec["listepersonnes"])["personne"]
            except (KeyError, TypeError, json.JSONDecodeError):
                continue
            if isinstance(p, list):
                p = p[0]
            adr = p.get("adresseSiegeSocial") or {}

            denom = p.get("denomination")
            if denom and denom not in seen["companies"]:
                seen["companies"].add(denom)
                pools["companies"].append(denom)

            ville = adr.get("ville")
            if ville and ville not in seen["cities"]:
                seen["cities"].add(ville)
                pools["cities"].append(ville)

            voie = " ".join(filter(None, [adr.get("numeroVoie"),
                                          adr.get("typeVoie"),
                                          adr.get("nomVoie")]))
            if voie and len(voie) > 5 and voie not in seen["addresses"]:
                seen["addresses"].add(voie)
                pools["addresses"].append(voie)

            siren = ((rec.get("registre") or [None])[0] or "").replace(" ", "")
            if siren and siren.isdigit() and siren not in seen["sirens"]:
                seen["sirens"].add(siren)
                pools["sirens"].append(siren)

            # personnes physiques : nom/prenom structures (bien plus fiable
            # que le parsing du champ administration)
            nom = p.get("nom")
            prenom = p.get("prenom") or ""
            if isinstance(prenom, list):
                prenom = prenom[0] if prenom else ""
            prenom = str(prenom).split(" ")[0]
            if nom and prenom:
                last = nom.title() if nom.isupper() else nom
                first = prenom.title() if prenom.isupper() else prenom
                key = f"{first} {last}"
                if re.fullmatch(r"[A-Za-zÀ-ÿ' -]+", key) and key not in seen["persons"]:
                    seen["persons"].add(key)
                    pools["persons"].append({"first": first, "last": last})

            for _, name in _ROLE_RE.findall(p.get("administration") or ""):
                # format etat civil "Nom, Prenoms"
                last, _, firsts = name.partition(",")
                last, first = last.strip(), firsts.strip().split(" ")[0]
                if not (last and first):
                    continue
                if last.isupper():
                    last = last.title()
                if first.isupper():
                    first = first.title()
                key = f"{first} {last}"
                if re.fullmatch(r"[A-Za-zÀ-ÿ' -]+", key) and key not in seen["persons"]:
                    seen["persons"].add(key)
                    pools["persons"].append({"first": first, "last": last})
    return pools


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--out", default="data/real_values_pool.json")
    args = ap.parse_args()

    pools = harvest(args.n)
    json.dump(pools, open(args.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in pools.items()}, "->", args.out)


if __name__ == "__main__":
    main()

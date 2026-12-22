"""Corpus v15 (22/12/2026) : sortir de nos propres gabarits.

Constat : sur des jeux que nous n'avons pas fabriques, v14 etait depasse par
des modeles sortis depuis (organisations, dates, formats etrangers). Le
corpus v15 ajoute au synthetique metier des sources tierces et du texte reel :

- synthetique maison a valeurs BODACC, casse des societes recalee (recasse.py)
- kiji-pii-training-data, tranche francaise (Dataiku, Apache-2.0)
- synthetic_pii_finance_multilingual, tranche francaise, TRAIN (Gretel, Apache-2.0)
- MAPA, documents d'entrainement seulement (CC-BY-4.0, annotation humaine)
- WikiNER-fr-gold hors phrases de bench_wikiner (CC-BY-4.0)
- paragraphes reels de FineWeb2 (ODC-By) et courriers generes, annotes par un
  grand modele ouvert (Qwen3.6-35B-A3B, Apache-2.0)

Jeux de test jamais vus ici : MAPA test (autres documents), Gretel test,
TheoDB/french-pii-eval, bench_*. TypicaAI/pii-masking-60k_fr est ecarte : sa
licence n'est pas declaree.

Type IGNORE : zone dont l'etiquette est discutable entre sources (pays dans
WikiNER) ; l'entrainement ne la compte ni juste ni fausse.

    python -m bench.corpus.v15 --travail DOSSIER --out corpus_v15.jsonl
"""

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

KIJI = {
    "FIRSTNAME": "PERSON", "SURNAME": "PERSON", "EMAIL": "EMAIL", "PHONENUMBER": "PHONE",
    "BUILDINGNUM": "ADDRESS", "STREET": "ADDRESS", "ZIP": "ADDRESS", "CITY": "CITY",
    "STATE": "IGNORE", "COUNTRY": "IGNORE", "DATEOFBIRTH": "DATE_BIRTH", "AGE": "AGE",
    "COMPANYNAME": "COMPANY", "URL": "URL", "USERNAME": "ACCOUNT", "PASSWORD": "SECRET",
    "SECURITYTOKEN": "SECRET", "IBAN": "IBAN", "CREDITCARDNUMBER": "CARD",
    "LICENSEPLATENUM": "PLATE", "IDCARDNUM": "REF", "PASSPORTID": "REF", "SSN": "NIR",
    "NATIONALID": "REF", "TAXNUM": "REF", "DRIVERLICENSENUM": "REF",
}
GRETEL = {
    "name": "PERSON", "first_name": "PERSON", "last_name": "PERSON", "company": "COMPANY",
    "date": "DATE", "date_of_birth": "DATE_BIRTH", "street_address": "ADDRESS",
    "email": "EMAIL", "phone_number": "PHONE", "iban": "IBAN", "bban": "ACCOUNT",
    "ssn": "NIR", "ipv4": "IP", "ipv6": "IPV6", "credit_card_number": "CARD",
    "credit_card_security_code": "SECRET", "password": "SECRET", "api_key": "SECRET",
    "account_pin": "SECRET", "customer_id": "REF", "employee_id": "REF",
    "passport_number": "REF", "driver_license_number": "REF", "user_name": "ACCOUNT",
    "swift_bic_code": "ACCOUNT", "bank_routing_number": "ACCOUNT",
}
PAYS = set("""France Allemagne Espagne Italie Belgique Suisse Luxembourg Royaume-Uni Angleterre
Écosse Irlande Portugal Pays-Bas Autriche Pologne Russie Ukraine Grèce Turquie Suède Norvège
Danemark Finlande Islande Hongrie Roumanie Bulgarie Serbie Croatie Slovénie Slovaquie Canada
États-Unis Mexique Brésil Argentine Chili Pérou Colombie Cuba Chine Japon Inde Corée Vietnam
Thaïlande Indonésie Australie Maroc Algérie Tunisie Égypte Libye Sénégal Mali Cameroun Congo
Iran Irak Israël Syrie Liban Europe Afrique Asie Amérique URSS Québec Bretagne Normandie
Provence Alsace Lorraine Bourgogne Corse Champagne Aquitaine Picardie Auvergne""".split())


def _mot(c):
    return c.isalnum()


def propre(texte, ents):
    """Annotations bornees, non decalees, sans chevauchement. None si le
    document est douteux : une annotation decalee apprend a mal couper."""
    out, pos = [], 0
    for e in sorted(ents, key=lambda e: (e["start"], -e["end"])):
        a, b = e["start"], e["end"]
        if b > len(texte) or a >= b:
            return None
        while a < b and texte[a].isspace():
            a += 1
        while b > a and texte[b - 1].isspace():
            b -= 1
        if (a and _mot(texte[a - 1]) and _mot(texte[a])) or \
                (b < len(texte) and _mot(texte[b - 1]) and _mot(texte[b])):
            return None
        if a >= b or a < pos:
            continue
        out.append({"start": a, "end": b, "type": e["type"], "value": texte[a:b]})
        pos = b
    return out


def fusionne(texte, ents):
    """« Claire » + « Tremblay » = une personne ; numero + rue + code = une adresse."""
    out = []
    for e in ents:
        p = out[-1] if out else None
        if p and p["type"] == e["type"] in ("PERSON", "ADDRESS") and \
                re.fullmatch(r"[ ,]{1,2}", texte[p["end"]:e["start"]]):
            p["end"] = e["end"]
            p["value"] = texte[p["start"]:p["end"]]
        else:
            out.append(dict(e))
    return out


_MOT_NOM = re.compile(r"[A-ZÀ-Þ][\wÀ-ÿ'’-]{2,}")


def toutes_les_mentions(texte, ents):
    """Kiji n'annote un nom qu'a sa PREMIERE mention. Appris tel quel, cela
    enseigne a ignorer « Claire » des la deuxieme phrase : premiere v15, fuite
    des personnes 0,7 % -> 5,4 % sur TheoDB. On etiquette toutes les reprises."""
    out = list(ents)
    pris = [False] * len(texte)
    for e in ents:
        pris[e["start"]:e["end"]] = [True] * (e["end"] - e["start"])
    formes = []
    for e in ents:
        if e["type"] == "PERSON":
            formes += [(m, "PERSON") for m in _MOT_NOM.findall(texte[e["start"]:e["end"]])]
        elif e["type"] == "COMPANY":
            formes.append((texte[e["start"]:e["end"]], "COMPANY"))
    for forme, ty in sorted(set(formes), key=lambda f: -len(f[0])):
        for m in re.finditer(rf"(?<!\w){re.escape(forme)}(?!\w)", texte):
            if not any(pris[m.start():m.end()]):
                pris[m.start():m.end()] = [True] * len(forme)
                out.append({"start": m.start(), "end": m.end(), "type": ty, "value": forme})
    return sorted(out, key=lambda e: e["start"])


# « noms » de Gretel qui n'en sont pas : Veuillez, Le Freelance, [Votre nom]
_FAUX_NOM = re.compile(r"[\[\]_{}<>]|^(?:l[ea]s?|un|une|des|du|votre|notre|mon|autres?|ch[eè]re?s?|veuillez|contrat|acheteur|"
                       r"vendeur|client|cliente|revenus?|montant|date|nom|total|signature|soci[ée]t[ée]|banque|objet|"
                       r"emprunteur|pr[êe]teur|assur[ée]|b[ée]n[ée]ficiaire|titulaire|actionnaire|partie|propri[ée]taire|"
                       r"directeur|responsable|employ[ée]ur?|salari[ée])\b", re.IGNORECASE)
_SANS_MAJ = re.compile(r"^[^A-ZÀ-Þ]*$")


def source(nom, lignes):
    bons = rejet = 0
    for t, ents in lignes:
        e = propre(t, ents)
        if e is None or not t.strip():
            rejet += 1
            continue
        bons += 1
        e = fusionne(t, e)
        if nom in ("kiji", "gretel"):
            e = toutes_les_mentions(t, e)
        yield {"domain": nom, "text": t, "entities": e}
    print(f"  {nom}: {bons} gardes, {rejet} rejetes", flush=True)


def kiji():
    from datasets import load_dataset
    for r in load_dataset("DataikuNLP/kiji-pii-training-data", split="train"):
        if r["language"] != "French":
            continue
        yield r["text"], [{"start": m["start"], "end": m["end"], "type": KIJI.get(m["label"], "IGNORE")}
                          for m in r["privacy_mask"]]


def gretel():
    from datasets import load_dataset
    for r in load_dataset("gretelai/synthetic_pii_finance_multilingual", split="train"):
        if r["language"] != "France":
            continue
        sp = json.loads(r["pii_spans"]) if isinstance(r["pii_spans"], str) else r["pii_spans"]
        t = r["generated_text"]

        def type_de(s):
            v = t[s["start"]:s["end"]]
            ty = GRETEL.get(s["label"], "IGNORE")
            return "IGNORE" if ty == "PERSON" and (_FAUX_NOM.search(v) or _SANS_MAJ.match(v)) else ty
        yield t, [{"start": s["start"], "end": s["end"], "type": type_de(s)} for s in sp]


def wikiner(exclus, rng):
    from bench.real import wikiner as W
    segs = [s for s in (W.to_segment(x) for x in W._sentences()) if s["text"] not in exclus]
    rng.shuffle(segs)
    i = 0
    while i < len(segs):
        n = rng.choice([1, 1, 2, 3, 4])
        t, ents = "", []
        for s in segs[i:i + n]:
            d = len(t)
            t += s["text"] + " "
            for e in s["entities"]:
                ty = "IGNORE" if e["type"] == "CITY" and set(e["value"].split()) & PAYS else e["type"]
                ents.append({"start": e["start"] + d, "end": e["end"] + d, "type": ty})
        yield t.rstrip(), ents
        i += n


def jsonl(p, types=None):
    for l in open(p, encoding="utf-8"):
        d = json.loads(l)
        yield d["text"], [{**e, "type": (types or {}).get(e["type"], e["type"])} for e in d["entities"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--travail", required=True)
    ap.add_argument("--n-synth", type=int, default=30000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    W, rng, docs = Path(a.travail), random.Random(15), []

    from bench.corpus.recasse import recasse_doc
    from bench.synth.build import build_corpus
    syn = build_corpus(a.n_synth, seed=1515, noise_share=0.25, split="train", values="real", ref_label="REF")
    docs += [{**recasse_doc(d, rng), "domain": "synthetique"} for d in syn]
    docs += source("kiji", kiji())
    docs += source("gretel", gretel())
    docs += list(source("mapa", jsonl(W / "mapa_train.jsonl", {"ORG": "COMPANY"}))) * 4
    exclus = {json.loads(l)["text"] for l in open("data/bench_wikiner.jsonl", encoding="utf-8")}
    docs += source("wikiner", wikiner(exclus, rng))
    # les 400 premiers de chaque silver servent a CHOISIR le modele, pas a l'entrainer
    for nom, fois in (("web", 1), ("courrier", 2)):
        l = list(source(nom, jsonl(W / f"{nom}_final.jsonl")))
        with open(W / f"dev_{nom}.jsonl", "w", encoding="utf-8") as f:
            for i, d in enumerate(l[:400]):
                f.write(json.dumps({"id": f"{nom}{i}", **d}, ensure_ascii=False) + "\n")
        docs += l[400:] * fois

    rng.shuffle(docs)
    with open(a.out, "w", encoding="utf-8") as f:
        for i, d in enumerate(docs):
            f.write(json.dumps({"id": f"v15-{i}", "domain": d["domain"], "text": d["text"],
                                "entities": d["entities"]}, ensure_ascii=False) + "\n")
    print(len(docs), Counter(d["domain"] for d in docs))
    print(Counter(e["type"] for d in docs for e in d["entities"]))


if __name__ == "__main__":
    main()

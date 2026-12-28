"""Corpus v16 (24/12/2026) : apprendre aussi ce qu'il ne faut PAS masquer.

Memes sources que la v15 (voir v15.py), avec ces changements :
- les zones « ni juste ni faux » des textes du web et des courriers sont
  tranchees une a une (trancher.py) ;
- une seconde relecture (organisations.py) separe le nom propre a un client,
  produit ou projet compris, de l'outil que tout le monde utilise ;
- 9 000 autres pages professionnelles du web et 7 000 textes de travail
  (comptes rendus, specifications, tableaux, tickets), dont environ un sur quatre sans
  aucune donnee personnelle (travail.py) ;
- moins de synthetique a gabarits, ou presque chaque nombre est une donnee.

Jeux de test jamais vus ici : les memes que la v15, plus les vrais documents
prives de 5000.dev, qui ne servent ni a entrainer ni a rediger une consigne.

    python -m bench.corpus.v16 --travail DOSSIER --out corpus_v16.jsonl
"""
import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

from bench.corpus.v15 import _MOT_NOM, gretel, jsonl, kiji, source, toutes_les_mentions, wikiner
from bench.corpus.trancher import _PAYS
from bench.detect.tools_filter import est_outil, invraisemblable


PAYS = _PAYS | set("""royaume uni|royaume-uni|états unis|états-unis|etats unis|etats-unis|usa|europe|afrique|asie|amérique|océanie|
nouvelle-zélande|afrique du sud|corée du sud|corée du nord|corée|arabie saoudite|émirats arabes unis|côte d'ivoire|côte d’ivoire|
burkina faso|bénin|togo|niger|nigeria|nigéria|ghana|gabon|tchad|guinée|mauritanie|madagascar|kenya|éthiopie|rwanda|angola|
colombie|pérou|venezuela|équateur|bolivie|uruguay|paraguay|cuba|haïti|jamaïque|pakistan|bangladesh|indonésie|malaisie|singapour|
thaïlande|philippines|taïwan|mongolie|kazakhstan|géorgie|arménie|azerbaïdjan|jordanie|qatar|koweït|yémen|afghanistan|népal|
estonie|lettonie|lituanie|slovaquie|slovénie|république tchèque|tchéquie|bosnie|albanie|macédoine|moldavie|biélorussie|chypre|malte|
monaco|andorre|union européenne|île-de-france|ile-de-france|auvergne-rhône-alpes|nouvelle-aquitaine|hauts-de-france|grand est|
pays de la loire|centre-val de loire|bourgogne-franche-comté|provence-alpes-côte d'azur|provence-alpes-côte d’azur|aquitaine|
languedoc-roussillon|midi-pyrénées|poitou-charentes|limousin|auvergne|rhône-alpes|franche-comté|picardie|champagne-ardenne""".replace("\n", "").split("|"))
_MOIS = re.compile(r"\b(?:janv|f[ée]vr|mars|avr|mai\b|juin|juil|ao[uû]t|sept|oct|nov|d[ée]c|jan|feb|mar|apr|may|jun|jul|aug|sep|dec)", re.I)
_DATE = re.compile(r"(?:le |au |du |dès le )?\d{1,2}(?:er)?|(?:19|20)\d\d(?:[/ –-]+(?:19|20)?\d\d)?|"
                   r"\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{1,2}\.(?:0[1-9]|1[0-2])(?:\.\d{2,4})?|(?:19|20)\d\d[/.-]\d{1,2}(?:[/.-]\d{1,2})?", re.I)
_HEURE = re.compile(r"[\sT,]+(?:[àa@] ?)?\d{1,2} ?[h:] ?\d{0,2}(?::\d\d)?(?:[.,]\d+)?Z?$", re.I)
_VOIE = re.compile(r"\b(?:rue|avenue|av|bd|boulevard|place|route|chemin|impasse|all[ée]es?|quai|cours|square|zone|ZA|ZI|ZAC|parc|"
                   r"b[âa]t|b[âa]timent|r[ée]sidence|lieu-dit|BP|CS|cedex|passage|faubourg|esplanade|villa|hameau|immeuble)\b", re.I)
_MACHINE = re.compile(r"(?=.*\d)(?:.*[-_])?(?:srv|serv(?:er|eur)?|prod|prd|db|sql|node|bkp|backup|poste|vps|nas|vm|preprod|staging|"
                      r"cluster|proxy|proxmox|esx|host)(?:[-_].*|\d+)", re.I)
_CHAPEAU = re.compile(r"^(?:l['’]|la |le |les )?(?:organisation|soci[ée]t[ée]|entreprise|cliente?|fournisseur|prestataire|partenaire)\s+(?=\S)", re.I)
_SERVICE = re.compile(r"\b(?:direction|service|[ée]quipe|d[ée]partement|licen[cs]e|foundation|comit[ée]|p[ôo]le)\b", re.I)


def applique_noms(d, zones):
    """Verdict de organisations.py : PROPRE devient COMPANY, NON redevient du texte."""
    par = {(e["start"], e["end"]): e for e in d["entities"]}
    for a, b, r in zones:
        e = par.get((a, b))
        if e and e["type"] not in ("COMPANY", "IGNORE"):
            continue
        if r == "PROPRE":
            par[(a, b)] = {"start": a, "end": b, "type": "COMPANY"}
        elif r == "NON" and e:
            del par[(a, b)]
        elif r == "DOUTE" and not e:
            par[(a, b)] = {"start": a, "end": b, "type": "IGNORE"}
    return list(par.values())


def borne(t, e):
    """Bornes et types au format de la reference : ni heure, ni « HT », ni pays."""
    a, b, ty = e["start"], e["end"], e["type"]
    v = t[a:b]
    if ty == "DATE":
        m = _HEURE.search(v)
        if m and m.start() > 3:
            b = a + m.start()
        m = re.match(r"(?:le|ce|du|au|en|d[èe]s le|depuis le)\s+(?=\S{3,})", t[a:b], re.I)
        a += m.end() if m and _MOIS.search(t[a:b]) else 0
        m = re.search(r"\s+(?:prochain|dernier)e?$", t[a:b], re.I)
        b -= len(m.group(0)) if m else 0
        v = t[a:b]
        annee = re.search(r"\b(?:19|20)\d\d\b", v) and not re.search(r"version|\d-?[A-Z]\b|[A-Z]-?\d", v)
        if not (_MOIS.search(v) or annee or _DATE.fullmatch(v)):
            return None
    elif ty == "AMOUNT":
        m = re.search(r"\s*(?:HT|TTC|(?:/|par) ?(?:mois|ans?|jour|semaine|heure|h|utilisateur|poste|personne))\s*$", v, re.I)
        b -= len(m.group(0)) if m else 0
    elif ty in ("CITY", "ADDRESS") and v.lower().strip() in PAYS:
        return None
    elif ty == "ADDRESS" and not any(c.isdigit() for c in v) and not _VOIE.search(v):
        from bench.detect.gazetteer import _index, _norm
        multi, mono, _ = _index()
        ty = "CITY" if _norm(v) in multi | mono else "IGNORE"
    elif ty == "PERSON" and (_SERVICE.search(v) or "," in v):
        ty = "IGNORE"
    elif ty == "COMPANY":
        m = _CHAPEAU.match(v)
        a += m.end() if m else 0
        if _MACHINE.fullmatch(t[a:b]):
            ty = "REF"
    if invraisemblable({"value": t[a:b], "type": ty}) or (ty == "COMPANY" and est_outil(t[a:b])):
        return None
    return {"start": a, "end": b, "type": ty} if a < b else None


def lit(neuf, ancien, noms):
    """Texte et etiquettes finales. Un nom de domaine etiquete avant relecture le reste."""
    verdicts = {}
    for l in open(noms, encoding="utf-8"):
        d = json.loads(l)
        verdicts[d["id"]] = d["zones"]
    avant = {}
    for l in open(ancien, encoding="utf-8"):
        d = json.loads(l)
        avant[d["id"]] = [e for e in d["entities"] if e["type"] == "URL"]
    for l in open(neuf, encoding="utf-8"):
        d = json.loads(l)
        pris = {(e["start"], e["end"]) for e in d["entities"]}
        for e in avant.get(d["id"], []):
            v = d["text"][e["start"]:e["end"]]
            if (e["start"], e["end"]) not in pris and "." in v and not est_outil(v):
                d["entities"].append(e)
        d["entities"] = [x for e in applique_noms(d, verdicts.get(d["id"], [])) if (x := borne(d["text"], e))]
        for e in d["entities"]:
            e["value"] = d["text"][e["start"]:e["end"]]
        yield d["text"], coherent(d["text"], valide(d["entities"]))


_SERVEUR = re.compile(r"^(?=.*\d)[A-Za-z0-9]+(?:[-_.][A-Za-z0-9]+)+$|^[A-Z]{2,}\d+$")
# exigence, cas de test, norme : un numero de travail, pas un dossier
_CODE = re.compile(r"^(?:TC|CT|CAS|REQ|EXI?G?|EF|ENF|UC|AC|TEST|ISO|IEC|NF|EN)(?:[-_ .]+[A-Z]{1,6})*[-_ .]*\d[\d.:-]*[a-z]?$", re.I)
_CHIFFRES = {"PHONE": 8, "SIRET": 14, "SIREN": 9, "CARD": 12, "NIR": 13, "IBAN": 14, "TVA": 9, "ACCOUNT": 4, "RG": 3}


def bon_format(e):
    """Etiquette corrigee, "IGNORE", ou None. Le grand modele range parfois
    « 13h30 » dans les telephones et « Jira » dans les plaques."""
    v, ty = e["value"], e["type"]
    n = sum(c.isdigit() or c in "xX" for c in v)
    if ty in ("PHONE", "SIRET", "SIREN", "CARD", "NIR", "TVA"):
        return ty if n >= _CHIFFRES[ty] else None if n < 6 else "IGNORE"
    if ty in ("IBAN", "ACCOUNT", "RG"):
        return ty if n >= _CHIFFRES[ty] or (ty == "ACCOUNT" and "." in v) else "IGNORE"
    if ty in ("IP", "IPV6"):
        return ty if re.search(r"\d+\.[\dx]+\.[\dx]+|:.*:", v) else "REF" if _SERVEUR.match(v) else None
    if ty == "PLATE":
        return ty if re.fullmatch(r"[A-Z]{2}[ -]?\d{3}[ -]?[A-Z]{2}|\d{1,4}[ -]?[A-Z]{2,3}[ -]?\d{2}", v) else "IGNORE"
    if ty == "EMAIL":
        return ty if re.search(r"\S@\S+\.\S", v) else "IGNORE"
    if ty == "URL":
        if " " in v:
            return "IGNORE"
        return ty if re.search(r"[./]", v) else "REF" if _SERVEUR.match(v) else "IGNORE"
    if ty == "SECRET":
        return "IGNORE" if len(v) < 5 or not re.search(r"\d", v) or _CODE.match(v) else ty
    if ty == "REF" and _CODE.match(v):
        return None
    return ty


def valide(ents):
    out = []
    for e in ents:
        ty = bon_format({**e, "value": e["value"].strip()})
        if ty:
            out.append({**e, "type": ty})
    return out


def coherent(t, ents):
    """Un nom etiquete une fois l'est partout, capitales comprises : jugee seule
    dans un en-tete, « BRUNEAU » passait pour un mot ordinaire."""
    ents = toutes_les_mentions(t, sorted(ents, key=lambda e: e["start"]))
    pris = [False] * len(t)
    for e in ents:
        pris[e["start"]:e["end"]] = [True] * (e["end"] - e["start"])
    noms = {m.upper() for e in ents if e["type"] == "PERSON"
            for m in _MOT_NOM.findall(t[e["start"]:e["end"]]) if len(m) > 3}
    for nom in noms:
        for m in re.finditer(rf"(?<!\w){re.escape(nom)}(?!\w)", t):
            if not any(pris[m.start():m.end()]):
                pris[m.start():m.end()] = [True] * len(nom)
                ents.append({"start": m.start(), "end": m.end(), "type": "PERSON", "value": nom})
    return sorted(ents, key=lambda e: e["start"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--travail", required=True)
    ap.add_argument("--n-synth", type=int, default=20000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    W, rng, docs = Path(a.travail), random.Random(16), []

    from bench.corpus.recasse import recasse_doc
    from bench.synth.build import build_corpus
    syn = build_corpus(a.n_synth, seed=1616, noise_share=0.25, split="train", values="real", ref_label="REF")
    docs += [{**recasse_doc(d, rng), "domain": "synthetique"} for d in syn]
    docs += source("kiji", kiji())
    docs += source("gretel", gretel())
    docs += list(source("mapa", jsonl(W / "mapa_train.jsonl", {"ORG": "COMPANY"}))) * 4
    exclus = {json.loads(l)["text"] for l in open("data/bench_wikiner.jsonl", encoding="utf-8")}
    docs += source("wikiner", wikiner(exclus, rng))
    # 100 pages professionnelles mises de cote AVANT l'entrainement, annotees a part
    test = set(json.load(open(W / "test_pro.json", encoding="utf-8")))
    # les premiers de chaque lot servent a CHOISIR le modele, pas a l'entrainer ;
    # web et courrier gardent les 400 memes que la v15
    for nom, fois, dev in (("web", 1, 400), ("courrier", 2, 400), ("travail", 2, 400), ("pro", 1, 400)):
        neuf, ancien = W / f"{nom}_v16.jsonl", W / f"{nom}_{'final' if nom in ('web', 'courrier') else 'silver'}.jsonl"
        l = [d for d in source(nom, lit(neuf, ancien, W / f"{nom}_org.jsonl")) if d["text"] not in test]
        with open(W / f"dev16_{nom}.jsonl", "w", encoding="utf-8") as f:
            for i, d in enumerate(l[:dev]):
                f.write(json.dumps({"id": f"{nom}{i}", **d}, ensure_ascii=False) + "\n")
        docs += l[dev:] * fois

    # un pays seul se laisse : dans Kiji et WikiNER il n'etait ni juste ni faux
    for d in docs:
        d["entities"] = [e for e in d["entities"]
                         if not (e["type"] == "IGNORE" and d["text"][e["start"]:e["end"]].lower() in PAYS)]
    rng.shuffle(docs)
    with open(a.out, "w", encoding="utf-8") as f:
        for i, d in enumerate(docs):
            f.write(json.dumps({"id": f"v16-{i}", "domain": d["domain"], "text": d["text"],
                                "entities": d["entities"]}, ensure_ascii=False) + "\n")
    print(len(docs), Counter(d["domain"] for d in docs))
    print(Counter(e["type"] for d in docs for e in d["entities"]))


if __name__ == "__main__":
    main()

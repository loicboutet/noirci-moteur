"""Seconde relecture (v16) : ce nom designe-t-il quelqu'un en particulier ?

Premiere relecture : « un logiciel : NON ». Trop large : le produit, le projet
ou l'application d'un client l'identifient autant que sa raison sociale, alors
que Word ou Stripe n'identifient personne. Trois reponses, deux passages :

    PROPRE        organisation, marque, produit ou projet qui designe quelqu'un
    CONNU         outil, plateforme ou produit que tout le monde utilise
    ORDINAIRE     pas un nom propre d'organisation

    python organisations.py travail/web_final.jsonl pred/v15_web.jsonl travail/web_org.jsonl
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.corpus.trancher import _PAYS, candidats, extrait  # noqa: E402
from bench.detect.tools_filter import MOTS_COURANTS, _norm, est_outil, invraisemblable  # noqa: E402

LOT = 40
AVIS = ["PROPRE", "CONNU", "ORDINAIRE"]
CONSIGNE = """On masque dans un texte français les noms qui permettent de savoir de quelle organisation il s'agit, avant de l'envoyer à une IA. Pour chaque valeur entre crochets dans son extrait, réponds par un seul mot.

PROPRE : le nom, le sigle ou la marque d'une organisation précise (entreprise, client, fournisseur, concurrent, cabinet, association, fédération, école, hôpital, administration, tribunal, média, club), ou le nom propre d'un produit, d'un logiciel métier, d'une application, d'un module ou d'un projet qui n'est pas universellement connu. Il peut s'écrire en minuscules, être fait de mots courants (« racines et ciel ») ou n'être qu'un sigle (« le client KTV »). Dans le doute entre PROPRE et CONNU, réponds PROPRE.

CONNU : un outil, une plateforme, un système, un langage ou un produit de grande consommation que tout le monde connaît et qui n'apprend rien sur les personnes du texte (Windows, Android, Excel, Google, Facebook, WhatsApp, iPhone, Java, SAP, Oracle, Salesforce, PlayStation), même avec un numéro de version.

ORDINAIRE : tout le reste. Mot courant même avec une majuscule, titre de rubrique, métier, fonction, service interne (« la direction commerciale »), sigle d'usage général (RH, TVA, PME, API, KPI), norme, loi, label, diplôme, format, nom de table, de colonne, de fichier ou de paramètre, pays, région, langue, peuple, œuvre, événement, maladie, médicament, matériel, nom d'une personne, morceau de phrase.

Réponds en JSON : un objet qui donne, pour chaque numéro, la réponse."""


def utile(v):
    if sum(c.isalpha() for c in v) < 2 or len(v) > 90 or "@" in v:
        return False
    return not (est_outil(v) or _norm(v) in MOTS_COURANTS or v.lower().replace(" ", "-") in _PAYS
                or invraisemblable({"value": v, "type": "DATE"}))


def main():
    from vllm import LLM, SamplingParams
    from vllm.sampling_params import StructuredOutputsParams

    src, fpred, dst = sys.argv[1:4]
    docs = [json.loads(l) for l in open(src, encoding="utf-8")]
    preds = {str(r["id"]): r["entities"] for r in map(json.loads, open(fpred, encoding="utf-8"))}
    llm = LLM("Qwen/Qwen3.6-35B-A3B-FP8", max_model_len=8192, gpu_memory_utilization=0.9, max_num_seqs=256,
              enable_prefix_caching=True, limit_mm_per_prompt={"image": 0, "video": 0})
    rng, demandes, cles = random.Random(17), [], []
    for i, d in enumerate(docs):
        t, formes = d["text"], {}
        du_modele = {(p["start"], p["end"]) for p in preds.get(str(d["id"]), []) if p["type"] == "COMPANY"}
        for a, b, ty in candidats(d, preds.get(str(d["id"]), [])):
            v = t[a:b]
            if ty not in ("COMPANY", "IGNORE", "MODELE") or not utile(v):
                continue
            if ty != "COMPANY" and v.islower() and not any(x <= a and b <= y for x, y in du_modele):
                continue
            formes.setdefault(v, []).append((a, b))
        for passe in (0, 1):
            f = list(formes.values())
            if passe:
                rng.shuffle(f)
            for j in range(0, len(f), LOT):
                lot = f[j:j + LOT]
                nums = [str(n + 1) for n in range(len(lot))]
                liste = "\n".join(f"{n + 1}. {extrait(t, *z[0])}" for n, z in enumerate(lot))
                schema = {"type": "object", "properties": {n: {"enum": AVIS} for n in nums},
                          "required": nums, "additionalProperties": False}
                demandes.append((
                    [{"role": "system", "content": CONSIGNE},
                     {"role": "user", "content": f"Texte :\n<<<\n{t[:6000]}\n>>>\n\nValeurs ({len(lot)}) :\n{liste}"}],
                    SamplingParams(temperature=0, max_tokens=16 * len(lot) + 40,
                                   structured_outputs=StructuredOutputsParams(json=schema))))
                cles.append((i, lot))
    print(len(docs), "docs,", len(demandes), "demandes", flush=True)
    rep = llm.chat([m for m, _ in demandes], [s for _, s in demandes],
                   chat_template_kwargs={"enable_thinking": False}, use_tqdm=False)
    avis = [{} for _ in docs]
    for (i, lot), r in zip(cles, rep):
        try:
            v = json.loads(r.outputs[0].text)
        except ValueError:
            continue
        for n, zones in enumerate(lot):
            for z in zones:
                avis[i].setdefault(z, []).append(v.get(str(n + 1)))
    bilan = Counter()
    with open(dst, "w", encoding="utf-8") as f:
        for d, x in zip(docs, avis):
            out = []
            for (a, b), v in sorted(x.items()):
                r = "PROPRE" if v.count("PROPRE") == 2 else "NON" if len(v) == 2 and "PROPRE" not in v else "DOUTE"
                out.append([a, b, r])
                bilan[r] += 1
            f.write(json.dumps({"id": d["id"], "zones": out}, ensure_ascii=False) + "\n")
    print(dict(bilan), flush=True)


if __name__ == "__main__":
    main()

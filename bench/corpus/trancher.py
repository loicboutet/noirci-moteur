"""Relecture des valeurs douteuses par le grand modele (v16, 24/12/2026).

Defaut de la v15 : tout ce que l'ancien modele masquait sans l'accord du grand
modele devenait IGNORE, donc ni juste ni faux a l'entrainement. « prochain »,
« 14h30 », « Directeur », « ERROR » y etaient par milliers : la v15 n'a jamais
ete corrigee sur ce qu'elle masque en trop.

Ici, chaque valeur etiquetee, chaque zone IGNORE et chaque detection en plus du
modele courant est montree au grand modele DANS SON TEXTE, deux fois, dans deux
ordres differents. La decision est dans `verdict` : une zone douteuse redevient
du texte ordinaire si le grand modele le dit, mais une personne ou une
coordonnee deja etiquetee n'est jamais retiree (essai du 24/12 : la relecture
seule effacait des prenoms).

    python trancher.py travail/web_final.jsonl travail/web_v16.jsonl [pred_modele.jsonl]
"""
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.detect.tools_filter import MOTS_COURANTS, _norm, est_outil, invraisemblable  # noqa: E402

TYPES = ["PERSON", "COMPANY", "ADDRESS", "CITY", "EMAIL", "PHONE", "DATE", "DATE_BIRTH", "IBAN", "NIR",
         "SIREN", "SIRET", "TVA", "CARD", "PLATE", "RG", "REF", "URL", "SECRET", "ACCOUNT", "AMOUNT", "IP", "AGE"]
LOT = 40
CONSIGNE = """Un outil masque les données identifiantes d'un texte français avant de l'envoyer à une IA. Il masque trop de choses, et le texte devient illisible. Pour chaque valeur proposée, entre crochets dans son extrait, dis si elle doit vraiment être masquée ICI, dans ce texte : donne son type, ou NON.

À masquer :
- PERSON : nom, prénom, initiales ou pseudonyme d'une personne. COMPANY : organisation précise, même désignée par un sigle, un mot courant ou en minuscules (client, fournisseur, employeur, cabinet, association, école, hôpital, administration locale, marque d'une entreprise partie prenante).
- CITY : commune, quartier ou lieu précis. ADDRESS : adresse postale, voie, code postal.
- DATE : jour du calendrier, mois, année ou période datée (« 12 mars », « juin 2024 », « le 8 »). DATE_BIRTH : naissance. AGE : âge d'une personne. AMOUNT : somme d'argent, y compris un nombre nu qui en est manifestement une dans un tableau.
- REF : numéro ou code qui désigne un dossier, client, contrat, commande, facture, matricule, ou un serveur ou une machine nommés. ACCOUNT, SECRET, RG, EMAIL, PHONE, URL, IP, IBAN, NIR, SIREN, SIRET, TVA, CARD, PLATE : leur sens habituel.

Réponds NON pour :
- un logiciel, une technologie, une plateforme ou un service grand public (Windows, Jira, AWS, WhatsApp, Google, Stripe), un format, une norme, un label, un diplôme, un produit, un médicament ;
- un nom de table, de colonne, de fonction, de fichier, de paramètre, un code d'erreur, un numéro de version, de page, d'article, d'exigence, de tâche ou d'étape ;
- une heure, une durée, un jour de la semaine seul, « prochain », « dernier », « T1 » ; un nombre, une quantité, un pourcentage, une note, une mesure ;
- un pays, une région, un continent, une nationalité, une langue ;
- un métier, une fonction, une civilité, un service (« la comptabilité »), un titre de rubrique, un mot courant même avec une majuscule, un sigle de métier (RH, TVA, SAV) ;
- une personne célèbre, un personnage ou un événement cité comme simple référence culturelle ;
- un exemple à remplir (« 06 XX XX XX XX », « [Votre nom] ») ;
- un morceau de mot ou de phrase qui n'identifie rien à lui seul.

Réponds en JSON : un objet qui donne, pour chaque numéro, le verdict."""
_VRAIE_DATE = re.compile(r"janv|f[ée]vr|mars|avr|mai\b|juin|juil|ao[uû]t|sept|oct|nov|d[ée]c|\b(?:19|20)\d\d\b|\d[/.-]\d", re.I)
_DEVISE = re.compile(r"[€$£]|euro|dollar|franc|\bEUR\b|\bCHF\b", re.I)
_PAYS = set("""france allemagne espagne italie belgique suisse luxembourg royaume-uni angleterre écosse irlande portugal
pays-bas autriche pologne russie ukraine grèce turquie suède norvège danemark finlande islande hongrie roumanie bulgarie
serbie croatie canada états-unis etats-unis usa mexique brésil argentine chili chine japon inde vietnam australie maroc
algérie tunisie égypte sénégal mali cameroun congo iran irak israël syrie liban europe afrique asie amérique québec bretagne
normandie provence alsace lorraine bourgogne corse occitanie paca martinique guadeloupe""".split())


def verdict(valeur, ty, x, y):
    """Type retenu, "IGNORE", ou None pour du texte ordinaire."""
    if ty not in ("IGNORE", "MODELE"):
        if invraisemblable({"value": valeur, "type": ty}):
            return None
        if ty == "COMPANY" and (est_outil(valeur) or _norm(valeur) in MOTS_COURANTS):
            return None
        if not x == y == "NON":
            return ty
        if ty == "COMPANY":
            return "IGNORE"
        if ty == "CITY":
            return None if valeur.lower().replace(" ", "-") in _PAYS else "IGNORE"
        if ty == "DATE":
            return ty if _VRAIE_DATE.search(valeur) else None
        if ty == "AMOUNT":
            return ty if _DEVISE.search(valeur) else None
        if ty == "URL":  # un domaine d'entreprise designe l'entreprise
            return ty if "." in valeur and not est_outil(valeur) else None
        return None if ty in ("REF", "AGE") else ty
    if x is None or y is None:
        return "IGNORE"
    if "NON" in (x, y):
        # le premier passage ne l'avait pas relevee non plus : deux voix contre une
        autre = y if x == "NON" else x
        nom = autre in ("PERSON", "COMPANY") and valeur[:1].isupper()
        return "IGNORE" if nom else None
    if x != y:
        return "IGNORE"
    if valeur.lower().replace(" ", "-") in _PAYS or invraisemblable({"value": valeur, "type": x}):
        return None
    return None if x == "COMPANY" and est_outil(valeur) else x


def extrait(t, a, b, marge=60):
    return (t[max(0, a - marge):a] + "[" + t[a:b] + "]" + t[b:b + marge]).replace("\n", " / ")


def rogne(t, a, b):
    while a < b and not (t[a].isalnum() or t[a] in "+@"):
        a += 1
    while b > a and not (t[b - 1].isalnum() or t[b - 1] in "€$%"):
        b -= 1
    return a, b


def candidats(d, pred):
    """Zones etiquetees ou IGNORE, puis les morceaux libres des detections du modele."""
    t = d["text"]
    pris = [False] * len(t)
    out = []
    for e in d["entities"]:
        out.append([e["start"], e["end"], e["type"]])
        pris[e["start"]:e["end"]] = [True] * (e["end"] - e["start"])
    for x in pred:
        a = None
        for k in range(x["start"], min(x["end"], len(t)) + 1):
            libre = k < min(x["end"], len(t)) and not pris[k]
            if libre and a is None:
                a = k
            if not libre and a is not None:
                u, w = rogne(t, a, k)
                a = None
                if w > u:
                    out.append([u, w, "MODELE"])
                    pris[u:w] = [True] * (w - u)
    return sorted(out)


def main():
    from vllm import LLM, SamplingParams
    from vllm.sampling_params import StructuredOutputsParams

    src, dst = sys.argv[1:3]
    docs = [json.loads(l) for l in open(src, encoding="utf-8")]
    preds = {}
    if len(sys.argv) > 3:
        preds = {str(r["id"]): r["entities"] for r in map(json.loads, open(sys.argv[3], encoding="utf-8"))}
    llm = LLM("Qwen/Qwen3.6-35B-A3B-FP8", max_model_len=8192, gpu_memory_utilization=0.9, max_num_seqs=256,
              enable_prefix_caching=True, limit_mm_per_prompt={"image": 0, "video": 0})
    rng, demandes, cles = random.Random(16), [], []
    zones = []
    for i, d in enumerate(docs):
        z = candidats(d, preds.get(str(d["id"]), []))
        zones.append(z)
        # une meme valeur du meme type n'est jugee qu'une fois par texte
        formes = {}
        for k, (a, b, ty) in enumerate(z):
            formes.setdefault((d["text"][a:b], ty), []).append(k)
        for passe in (0, 1):
            f = list(formes.values())
            if passe:
                rng.shuffle(f)
            for j in range(0, len(f), LOT):
                lot = f[j:j + LOT]
                liste = "\n".join(f"{n + 1}. {extrait(d['text'], *z[ks[0]][:2])}" for n, ks in enumerate(lot))
                nums = [str(n + 1) for n in range(len(lot))]
                schema = {"type": "object", "properties": {n: {"enum": ["NON"] + TYPES} for n in nums},
                          "required": nums, "additionalProperties": False}
                demandes.append((
                    [{"role": "system", "content": CONSIGNE},
                     {"role": "user", "content": f"Texte :\n<<<\n{d['text'][:6000]}\n>>>\n\nValeurs à juger ({len(lot)}) :\n{liste}"}],
                    SamplingParams(temperature=0, max_tokens=16 * len(lot) + 40,
                                   structured_outputs=StructuredOutputsParams(json=schema))))
                cles.append((i, passe, lot))
    print(len(docs), "docs,", sum(map(len, zones)), "zones,", len(demandes), "demandes", flush=True)
    rep = llm.chat([m for m, _ in demandes], [s for _, s in demandes],
                   chat_template_kwargs={"enable_thinking": False}, use_tqdm=False)
    avis = [{} for _ in docs]
    for (i, passe, lot), r in zip(cles, rep):
        try:
            v = json.loads(r.outputs[0].text)
        except ValueError:
            continue
        for n, ks in enumerate(lot):
            x = v.get(str(n + 1))
            for k in ks:
                avis[i].setdefault(k, {})[passe] = x
    bilan = Counter()
    with open(dst, "w", encoding="utf-8") as f:
        for i, d in enumerate(docs):
            ents = []
            for k, (a, b, ty) in enumerate(zones[i]):
                x, y = avis[i].get(k, {}).get(0), avis[i].get(k, {}).get(1)
                final = verdict(d["text"][a:b], ty, x, y)
                bilan[(ty if ty in ("IGNORE", "MODELE") else "ETIQUETE", "texte" if final is None else "IGNORE" if final == "IGNORE" else "donnee")] += 1
                if final:
                    ents.append({"start": a, "end": b, "type": final, "value": d["text"][a:b]})
            f.write(json.dumps({**d, "entities": ents}, ensure_ascii=False) + "\n")
    print(dict(bilan), flush=True)


if __name__ == "__main__":
    main()

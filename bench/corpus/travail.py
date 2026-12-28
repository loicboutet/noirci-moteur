"""Textes de travail pour la v16 : les genres ou la v15 masque trop.

    python travail.py generer N sortie.json     (grand modele, environnement vllm)
    python travail.py web N sortie.json         (FineWeb2, ODC-By, autres pages que la v15)

Un texte sur trois ne contient aucune donnee personnelle : il n'apprend au
modele qu'a ne rien masquer. Les autres citent peu de noms, au milieu de
nombres, de codes et de noms d'outils qui n'en sont pas.
"""
import json
import random
import re
import sys

GENRES = """un compte rendu de réunion de projet avec décisions, actions et responsables
la transcription automatique d'une visioconférence, avec minutages, hésitations et noms mal transcrits
un cahier des charges fonctionnel avec des exigences numérotées par des codes
une spécification technique qui décrit des tables, des colonnes et des fonctions
un ticket d'incident informatique avec extrait de journal d'erreurs
un procès-verbal de recette avec des numéros de cas de test et des résultats
un tableau de chiffres d'activité recopié depuis un tableur, commenté en quelques lignes
une note de synthèse commerciale avec objectifs, taux et comparaisons d'une année sur l'autre
un comparatif de logiciels avec avantages, limites et prix
un fil de discussion entre développeurs, avec noms de fichiers et de branches
une procédure interne étape par étape
une étude de marché avec segments, volumes et pourcentages
un support de formation avec exercices et durées
une offre d'emploi
un planning de projet par lots et par trimestres
un courriel interne court qui parle surtout d'outils et d'horaires
une réponse à un appel d'offres, partie méthodologie
une publication LinkedIn professionnelle
une fiche produit technique avec normes, dimensions et références de modèles
des notes prises pendant un appel avec un prospect, en style télégraphique
un rapport d'audit avec constats numérotés et niveaux de gravité
un article de blog d'entreprise
une foire aux questions d'un service en ligne
un plan de communication avec cibles, canaux et budget
une revue de code commentée""".split("\n")
SECTEURS = ["bâtiment", "comptabilité", "juridique", "santé", "logiciel", "transport", "restauration", "immobilier",
            "industrie", "association", "formation", "assurance", "commerce", "agence web", "agriculture", "énergie",
            "tourisme", "paysage", "logistique", "ressources humaines", "collectivité", "distribution"]
STYLES = ["phrases longues", "style sec", "quelques fautes de frappe", "ton familier", "ton formel",
          "beaucoup de sigles", "listes à tirets", "titres en majuscules", "tableau en texte brut", "sans ponctuation soignée"]
MOTS = """atelier horizon racine boussole colibri passerelle tandem lanterne caravelle marelle pivoine tilleul
comptoir sillage grenier verger relais fabrique ruche balise mosaique escale cabane trefle silex ardoise
phare moulin girouette bivouac canopee galet""".split()


def organisation(rng, marques):
    x = rng.random()
    if x < 0.3:
        return "".join(rng.choice("ABCDEFGHILMNOPRSTV") for _ in range(rng.choice([3, 3, 4])))
    if x < 0.55:
        n = " ".join(rng.sample(MOTS, rng.choice([1, 2, 2])))
        return rng.choice([n, n.title(), "les " + n, n.capitalize()])
    if x < 0.65:
        return rng.choice(MOTS).capitalize() + rng.choice(["soft", "tech", "care", "Connect", "Pro", "lab", "&Co", " Conseil"])
    return rng.choice(marques)


def generer(n, dst):
    from vllm import LLM, SamplingParams
    rng = random.Random(1600)
    pool = json.load(open("/w/depot/data/real_values_pool.json", encoding="utf-8"))
    marques = [l.strip() for l in open("/w/marques.txt", encoding="utf-8") if len(l.strip()) > 2]
    ms = []
    for i in range(n):
        genre, vide = rng.choice(GENRES), rng.random() < 0.33
        base = (f"Écris {genre}, en français, réaliste, comme on en trouve vraiment dans une entreprise "
                f"({rng.choice(STYLES)}). Secteur : {rng.choice(SECTEURS)}. ")
        if vide:
            base += ("Aucun nom de personne, aucun nom d'entreprise cliente ou partenaire, aucune adresse, aucun "
                     "contact, aucune date précise ni somme d'argent. Mets en revanche des nombres nus, quantités, "
                     "pourcentages, durées, heures, numéros de version ou d'étape, codes, et des noms d'outils ou de normes. ")
        else:
            p = [rng.choice(pool["first_names_insee"]).title() + " " + rng.choice(pool["persons"])["last"].title()
                 for _ in range(rng.randint(1, 3))]
            o = [organisation(rng, marques) for _ in range(rng.randint(1, 3))]
            base += (f"Cite naturellement, sans les présenter ni les mettre entre guillemets : personnes {', '.join(p)} "
                     f"(souvent par le prénom seul) ; organisations {', '.join(o)}, écrites exactement ainsi. ")
            if rng.random() < 0.5:
                base += "Ajoute une ou deux dates et un ou deux montants. "
            if rng.random() < 0.3:
                base += "Cite un ou deux serveurs ou machines par leur nom technique. "
            base += "Mets aussi des nombres nus, durées, heures, versions, codes d'exigence et noms d'outils. "
        ms.append([{"role": "user", "content": base + "Entre 100 et 400 mots. Donne seulement le texte."}])
    llm = LLM("Qwen/Qwen3.6-35B-A3B-FP8", max_model_len=4096, gpu_memory_utilization=0.9, max_num_seqs=256,
              limit_mm_per_prompt={"image": 0, "video": 0})
    r = llm.chat(ms, SamplingParams(temperature=1.0, top_p=0.95, max_tokens=900, seed=16),
                 chat_template_kwargs={"enable_thinking": False}, use_tqdm=False)
    docs = [{"id": f"t{i}", "domain": "travail", "text": x.outputs[0].text.strip()} for i, x in enumerate(r)]
    docs = [d for d in docs if 200 < len(d["text"]) < 4000]
    json.dump(docs, open(dst, "w", encoding="utf-8"), ensure_ascii=False)
    print(len(docs), "textes")


PRO = re.compile(r"\b(r[ée]union|projet|logiciel|application|version|planning|base de donn[ée]es|cahier des charges|"
                 r"utilisateurs?|donn[ée]es|proc[ée]dure|[ée]tape|formation|indicateurs?|objectifs?|budget|chantier|"
                 r"maintenance|installation|serveur|module|devis|prestataire|tableau|trimestre)\b", re.I)
SIGNE = re.compile(r"\d|\b[A-Z]{2,5}\b")


def web(n, dst):
    from datasets import load_dataset
    rng = random.Random(1601)
    vus = {json.loads(l)["text"][:80] for l in open("/w/travail/web_final.jsonl", encoding="utf-8")}
    d = load_dataset("HuggingFaceFW/fineweb-2", name="fra_Latn", split="train", streaming=True)
    out = []
    for r in d.shuffle(seed=1602, buffer_size=5000):
        blocs, m = [], []
        for p in (p.strip() for p in r["text"].split("\n")):
            if p:
                m.append(p)
                if sum(map(len, m)) > rng.randint(300, 1300):
                    blocs.append("\n".join(m))
                    m = []
        rng.shuffle(blocs)
        for t in blocs[:3]:
            if 250 <= len(t) <= 1800 and len(PRO.findall(t)) >= 3 and len(SIGNE.findall(t)) >= 4 and t[:80] not in vus:
                vus.add(t[:80])
                out.append({"id": f"p{len(out)}", "domain": "pro", "text": t})
                break
        if len(out) >= n:
            break
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False)
    print(len(out), "textes")


if __name__ == "__main__":
    {"generer": generer, "web": web}[sys.argv[1]](int(sys.argv[2]), sys.argv[3])

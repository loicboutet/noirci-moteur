# -*- coding: utf-8 -*-
"""Fige engine/parite/vecteurs.json : textes et spans produits par la REFERENCE
(detecteur « noirci »), rejoues en CI par Ruby et Rust.

    python engine/parite/generer_vecteurs.py              # regenere regles
                                                          # ET vecteurs
    python engine/parite/generer_vecteurs.py --verifier   # la reference n'a
                                                          # pas derive (CI)

Les spans « avec_modele » ne valent que pour le modele dont l'empreinte est
notee dans le fichier : quand le modele change, il faut regenerer.

Textes entierement synthetiques : ce fichier est versionne.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
FICHIER = ICI / "vecteurs.json"
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "engine" / "ruby"))
from engine.parite.reference import dossier_modele  # noqa: E402
from gen_parity_vectors import TEXTES  # noqa: E402

REMPLISSAGE = ("Le comité a passé en revue les points ouverts et reporte sa "
               "décision à une prochaine séance. ") * 60

CIBLES = [
    "La société Vermeulin Bâtiment confirme.",
    "Nous utilisons Pennylane et GoCardless pour la compta.",
    "On a comparé EBP, Pennylane et Sage avec Héléna Fauré.",
    "Mme Hélène Fauré (FAURE) confirme 12\u202f500\u00a0€ pour Évry\u00a0; H. Fauré signe.",
    "Rue des Lilas à partir du 12 juillet, 6 avenue Jean Jaurès à Évreux.",
    "Claire Baudry suit le dossier.\n\nCordialement,\nBAUDRY\nM. Baudry et C. Baudry",
    "Contrat avec Verrerie Delaunay. VERRERIE DELAUNAY confirme, pas la verrerie delaunay.",
    "ArtHur FerRand et MARÉChAL signent le compte rendu.",
    "Envoyez-le par Zoom, Stripe.com ou Excel à Julien Mercier de chez Atelier Morvan.",
    "👍 Merci Sophie 🙂, la société Kerbrat Frères de Saint-Brieuc a payé.",
    "Le courrier de MEYER\nTRANSPORTS date du 26\nnovembre 2025.",
    "Réf. client KX-88213-A, compte 00012345678, mot de passe : Azerty#2026 ; voir intranet.exemple.org/x.",
    "Call +44 20 7946 0958 or +1 (415) 555-0132, budget $4,500 and £300, due 12-Mar-2026.",
    "NIR 2 93 07 75 116 001 87, carte 4111 1111 1111 1111, IP 10.0.0.12, secret token=abcDEF_123456.",
    "Bonjour, ici la Straße et le café Œuf-en-Ternois près de St-Malo, surface 45 m².",
    # ce qui ne doit plus etre masque (23/12/2026), a cote de ce qui doit le rester
    "Réunion vendredi à 14h30 avec Hélène Fauré, ou lundi matin, dans deux semaines, pendant 45 minutes.",
    "00:33:09 Julien Mercier : on se revoit jeudi 5 à 10h, puis le 8 et le 14/12.\n00:34:15 Hélène Fauré : 11:00 AM me va.",
    "Tarif HT de 1 200 € /mois, TTC en sus, 20 à 200 salariés, remise de 75 %.",
    "Nous utilisons Outlook, Teams et Copilot, une API, un MCP et Rails ; le CODIR valide avec API Restauration.",
    "Docteur Xavier Perrot, conventionné secteur 1, valeur 10, budget EUR 250.",
    "La mise en place depuis mardi 27 continue place Bellecour 12 ; IPv6 2001:db8::8a2e:370:7334.",
    # v16 (24/12/2026) : pays, versions, lots, plannings restent en clair
    "Notre filiale en Belgique et le client de Lyon, France ; livraison Cameroun, Togo et Bénin au T1 ou en semaine 42.",
    "Le lot 2 passe en version 4.2, support 24/7, build 14.0.3560, norme ISO 9001:2015 ; fuite d'eau au 22 Camus.",
    "La route est encore longue pour les 95 autres : 8 millions de tonnes, 10 ans d'expérience, budget 3 millions d'euros.",
    "On a vu les ateliers Ruche Galet chez KTV avec leur appli Silexo, sur le serveur SRV-PROD-04, le 12.07 rue Galilée 4.",
    # 28/12/2026 : dates et montants restent en clair par defaut, leur type compte
    "Mme Claire Baudry, née le 12/03/1975 à Lyon ; M. Morel, né à Lyon 3e (69) le 4 juillet 1982, reçu le 14/11/2026.",
    "Nom : Baudry\nDate de naissance\n12.03.1975\nDDN 12.03.1975, admise le 02/12/2026. Il ne viendra pas le 03/12/2026.",
    "Nom;Prénom;Naissance;Entrée\nBaudry;Claire;12/03/1975;01/09/2020\nMorel;Jean;04/07/1982;15/01/2021",
    "M. Jean Avril et Mme Claire Janvier ont signé en avril. Avril paiera 300 €, dossier 12 345 678.",
    "La société Atelier 1975, 12 rue du 8 mai 1945, 69003 Lyon, doit 4 500 € depuis 1975.",
    REMPLISSAGE + "Bien à vous, Aurélien Kermarrec, société Tissages Le Goff, 06 12 34 56 78.",
]

VOCABULAIRE = [
    "5000 # l'agence",
    "5000.dev = COMPANY",
    "Zéphyrine Oktav = PERSON",
    "Projet Héron",
]

TEXTES_VOCABULAIRE = [
    "Chez 5000.dev, ZEPHYRINE OKTAV a vu 5000 € pour le projet héron et Projet Héron.",
    "Le dev de 5000 avance ; écrire à contact@5000.dev avant 5000 HT.",
]


def empreinte(chemin):
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def reference(cas, vocabulaire, sans_modele):
    """Chaque configuration dans son processus : la reference se regle par
    des globales."""
    with tempfile.TemporaryDirectory() as tmp:
        commande = [sys.executable, "-B", str(ICI / "reference.py")]
        if sans_modele:
            commande.append("--sans-modele")
        if vocabulaire:
            chemin = Path(tmp) / "vocabulaire.txt"
            chemin.write_text("\n".join(vocabulaire) + "\n", encoding="utf-8")
            commande += ["--vocabulaire", str(chemin)]
        res = subprocess.run(
            commande, check=True, capture_output=True, encoding="utf-8",
            env=dict({"NOIRCI_FILS": "1"}, **os.environ),
            input="".join(json.dumps({"id": c["id"], "text": c["text"]}) + "\n" for c in cas))
    return [[[s["start"], s["end"], s["type"]] for s in json.loads(l)["entities"]]
            for l in res.stdout.split("\n") if l]


def construire(avec_modele):
    groupes = []
    for nom, vocabulaire, textes in (("general", [], TEXTES + CIBLES),
                                     ("vocabulaire", VOCABULAIRE, TEXTES_VOCABULAIRE)):
        cas = [{"id": f"{nom}-{i:03d}", "text": t} for i, t in enumerate(textes, 1)]
        for c, spans in zip(cas, reference(cas, vocabulaire, sans_modele=True)):
            c["sans_modele"] = spans
        if avec_modele:
            for c, spans in zip(cas, reference(cas, vocabulaire, sans_modele=False)):
                c["avec_modele"] = spans
        groupes.append({"vocabulaire": vocabulaire, "cas": cas})
    return groupes


def masques(texte, spans):
    return {i for d, f, _ in spans for i in range(d, f) if texte[i].isalnum()}


def main():
    verifier = "--verifier" in sys.argv
    modele = dossier_modele() / "model_int8.onnx"
    avec_modele = modele.exists() and "--sans-modele" not in sys.argv
    if not verifier:
        assert avec_modele, f"modele absent : {modele}"
        import engine.parite.generer_regles as regles
        regles.main()
        contenu = {"modele_sha256": empreinte(modele), "groupes": construire(True)}
        FICHIER.write_text(json.dumps(contenu, ensure_ascii=False, separators=(",", ":"))
                           .replace('{"id"', '\n{"id"') + "\n", encoding="utf-8")
        cas = [c for g in contenu["groupes"] for c in g["cas"]]
        # le jeu de la couche motifs seule, rejoue par test_parity_detect.rb
        import gen_parity_vectors
        gen_parity_vectors.main()
        print(f"{len(cas)} cas, {sum(len(c['avec_modele']) for c in cas)} spans avec modele")
        return

    fige = json.loads(FICHIER.read_text(encoding="utf-8"))
    avec_modele = avec_modele and fige["modele_sha256"] == empreinte(modele)
    cles = ["sans_modele"] + (["avec_modele"] if avec_modele else [])
    # Meme regle que test_vecteurs.rb : l'int8 varie d'un processeur a l'autre.
    # Avec NOIRCI_TOLERE_CALCUL=1 (en CI) et avec modele, on compare les
    # caracteres masques et on admet deux cas limites, affiches en entier.
    tolere = os.environ.get("NOIRCI_TOLERE_CALCUL") == "1"
    ecarts, limites = [], 0
    for attendu, obtenu in zip(fige["groupes"], construire(avec_modele)):
        for a, b in zip(attendu["cas"], obtenu["cas"]):
            if a["text"] != b["text"]:
                ecarts.append(f"{a['id']} (texte)")
                continue
            for k in cles:
                if a[k] == b[k]:
                    continue
                if tolere and k == "avec_modele":
                    if masques(a["text"], a[k]) == masques(b["text"], b[k]):
                        print(f"etiquette differente, memes caracteres masques : {a['id']}")
                        continue
                    limites += 1
                    print(f"cas limite {a['id']} : obtenu {b[k]} / fige {a[k]}")
                    if limites <= 2:
                        continue
                ecarts.append(f"{a['id']} ({k})")
    nombre = sum(len(g["cas"]) for g in fige["groupes"])
    if nombre != len(TEXTES) + len(CIBLES) + len(TEXTES_VOCABULAIRE):
        ecarts.append("la liste des cas a change")
    if ecarts:
        print("la reference ne donne plus les vecteurs figes : " + ", ".join(ecarts))
        sys.exit(1)
    print(f"reference conforme aux vecteurs ({' et '.join(cles)})")


if __name__ == "__main__":
    main()

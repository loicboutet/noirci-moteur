"""Jeu d'eval reel n°2 : documents fictifs realistes rediges main.

Analyse §4.3 : l'eval melange du reel (BODACC) et des "documents fictifs
realistes relus humainement". Ces textes sont rediges librement, UN par UN
(pas de pool reutilise, aucun rapport avec les gabarits train/eval du
synthetique) : mise en page reelle (en-tetes, sauts de ligne, listes),
tournures variees, pieges naturels. Les identifiants passent par les
generateurs pour avoir des checksums valides, comme dans un vrai document.

⚠️ Statut : rediges et pre-annotes par l'agent — A RELIRE HUMAINEMENT avant
de citer les chiffres a l'exterieur.

Usage :
    python -m bench.real.handwritten --out data/bench_real_fictif.jsonl
"""

import argparse
import json
import random

from bench.pii.generators import PiiFactory
from bench.synth.build import fill_template

DOCS = [
    "Cabinet {person1}\nAvocat au barreau de {city1}\n\nMadame, Monsieur,\n\n"
    "Je vous informe que le tribunal a rendu sa décision dans l'affaire qui "
    "vous oppose à votre ancien employeur. Le jugement du {date1} vous "
    "alloue {amount1} au titre des salaires impayés, outre {amount2} pour "
    "licenciement sans cause réelle et sérieuse.\n\nL'exécution interviendra "
    "par virement sur votre compte {iban1}. Je reste joignable au {phone1}.\n\n"
    "Bien à vous,\nMe {person1_v}",

    "EXTRAIT DES MINUTES DU GREFFE\n\nAudience publique du {date1}\n\nLa "
    "société {company1}, prise en la personne de son représentant légal, "
    "a formé opposition à l'ordonnance d'injonction de payer n° {rg1} "
    "signifiée le {date2}. {person1}, huissier de justice à {city1}, a "
    "dressé procès-verbal de signification. Le montant en principal s'élève "
    "à {amount1}.",

    "De : {email1}\nÀ : {email2}\nObjet : TVA T2\n\n"
    "Bonjour {person1_v},\n\nPeux-tu vérifier la déclaration de TVA du "
    "trimestre ? Le numéro intracommunautaire de notre nouveau fournisseur "
    "est {tva1} et son SIRET {siret1}. Leur RIB pour le règlement : "
    "{iban1}.\n\nMerci d'avance,\n{person2}",

    "CONSTAT AMIABLE — accident du {date1}\n\nVéhicule A : {plate1}, "
    "conduit par {person1}, assuré police n° {ref1}.\nVéhicule B : "
    "{plate2}, conduit par {person2}, demeurant {address1} à {city1}.\n"
    "Croquis joint. Blessés : non. Dégâts matériels estimés à {amount1}.\n"
    "Témoin : {person3}, joignable au {phone1}.",

    "Ma chère Madame {person1_v},\n\nComme convenu lors de notre rendez-vous "
    "du {date1}, je vous confirme que la succession de votre père, "
    "{person2}, né le {date_birth1} à {city1}, comprend le bien cadastré "
    "{cadastre1} ainsi qu'un portefeuille de titres.\n\nLes droits à régler "
    "s'élèvent à {amount1}. Mon étude reste à votre disposition.\n\n"
    "Me {person3}, notaire",

    "FICHE DE RENSEIGNEMENTS — Inscription école de musique\n\nÉlève : "
    "{person1}, né le {date_birth1}\nResponsable légal : {person2}\n"
    "Adresse : {address1}, {city1}\nTéléphone : {phone1}\nEmail : "
    "{email1}\nCotisation annuelle : {amount1}, réglée par carte "
    "{card1}.\nAutorisation de sortie : oui.",

    "wesh tu peux me faire le virement stp\nc'est urgent, le proprio "
    "menace\n{iban1}\nau nom de {person1}\nje te rembourse à la paie "
    "promis\nmon 06 a changé c'est le {phone1}",

    "PROCÈS-VERBAL D'ASSEMBLÉE GÉNÉRALE EXTRAORDINAIRE\n\nLe {date1}, les "
    "associés de {company1} (SIREN {siren1}), réunis au siège sis "
    "{address1} à {city1}, ont décidé :\n1. La révocation de "
    "{person1} de ses fonctions de gérant ;\n2. La nomination de "
    "{person2}, demeurant {address2}, en qualité de nouveau gérant ;\n"
    "3. Le transfert du siège social.\n\nPour extrait certifié conforme, "
    "{person2_v}.",

    "Objet : votre dossier de surendettement n° {ref1}\n\nMadame "
    "{person1_v},\n\nLa commission a déclaré votre dossier recevable le "
    "{date1}. Vos créances déclarées s'élèvent à {amount1}, dont "
    "{amount2} au titre du crédit renouvelable souscrit auprès de "
    "{company1}.\n\nVotre référence NIR pour la CAF : {nir1}. Merci de ne "
    "communiquer ce numéro à aucun tiers.\n\nLe secrétariat de la "
    "commission, {city1}",

    "ORDONNANCE DE ROULEMENT — Copropriété « Les Terrasses »\n\nSuite au "
    "dégât des eaux du {date1} affectant le lot 12, l'expert "
    "{person1} (cabinet {company1}) passera le {date2} entre 9 h et "
    "12 h. Contact syndic : {phone1} ou {email1}. Les travaux, chiffrés à "
    "{amount1}, seront votés à la prochaine AG.",

    "RECU POUR SOLDE DE TOUT COMPTE\n\nJe soussigné(e) {person1}, "
    "demeurant {address1} à {city1}, reconnais avoir reçu de la société "
    "{company1} la somme de {amount1} pour solde de tout compte.\n\nFait à "
    "{city1}, le {date1}, en deux exemplaires.\n\nSignature précédée de la "
    "mention « bon pour solde de tout compte »\n{person1_v}",

    "Docteur {person1}\nMédecine générale — conventionné secteur 1\n\n"
    "Certificat médical\n\nJe certifie avoir examiné ce jour "
    "{person2}, né le {date_birth1}, et constaté que son état de santé "
    "nécessite un arrêt de travail de 10 jours à compter du {date1}.\n\n"
    "Certificat établi à la demande de l'intéressé pour faire valoir ce "
    "que de droit.\nFait à {city1}, le {date1}.",

    "AVIS D'ÉCHÉANCE — Assurance habitation\n\nContrat : {ref1}\nAssuré : "
    "{person1}, {address1}, {city1}\nPériode : du {date1} au {date2}\n"
    "Prime annuelle : {amount1}\n\nSans opposition de votre part, le "
    "prélèvement sera effectué sur le compte {iban1} le 5 du mois "
    "prochain. Service client : {phone1}.",

    "Monsieur le Président du tribunal judiciaire de {city1},\n\nJ'ai "
    "l'honneur de solliciter l'aide juridictionnelle totale dans le litige "
    "m'opposant à {company1}. Mes ressources mensuelles s'élèvent à "
    "{amount1}. Je suis né le {date_birth1} à {city2} et demeure "
    "{address1}.\n\nDans l'attente, je vous prie d'agréer l'expression de "
    "ma considération distinguée.\n\n{person1}\nNIR : {nir1}",

    "== Note interne — confidentiel ==\nSujet : anomalie paie de "
    "{person1_v}\n\nLe virement du salaire de {person1} (matricule "
    "{ref1}) est parti deux fois le {date1} : {amount1} au lieu de "
    "{amount2}. L'IBAN concerné finit par les chiffres de {iban1}. Voir "
    "avec la banque pour le rappel de fonds ; le salarié a été prévenu au "
    "{phone1}.",

    "CONTRAT DE LOCATION SAISONNIÈRE\n\nEntre {person1}, propriétaire du "
    "gîte « Les Oliviers » situé {address1} à {city1}, et {person2}, "
    "domicilié {address2}, il est convenu la location du {date1} au "
    "{date2} pour {amount1}, arrhes de {amount2} versées ce jour par "
    "carte {card1}.\n\nLe solde sera réglé à l'arrivée. Remise des clés "
    "par {person1_v} ({phone1}).",

    "Relevé de décisions — comité d'entreprise du {date1}\n\nPrésents : "
    "{person1}, {person2}, {person3}.\nExcusé : {person4}.\n\nLe budget "
    "des œuvres sociales est fixé à {amount1}. Les chèques-vacances seront "
    "commandés auprès de {company1} avant le {date2}. Contact "
    "fournisseur : {email1}.",

    "AVIS DE PASSAGE\n\nNous sommes passés ce jour {date1} pour la "
    "relève du compteur au {address1}, en votre absence.\n\nMerci de "
    "transmettre votre index avant le {date2} sur votre espace client ou "
    "au {phone1}. Référence client : {ref1}. À défaut, votre facture sera "
    "estimée sur la base de {amount1}.",

    "Maître,\n\nJe fais suite à la mise en demeure reçue de votre cabinet "
    "au nom de {company1}. Je conteste formellement la créance de "
    "{amount1} : la facture visée a été réglée par virement du compte "
    "{iban1} le {date1}, ainsi qu'en atteste le relevé joint.\n\nSans "
    "régularisation de votre part sous quinzaine, je saisirai le "
    "médiateur.\n\n{person1}\n{address1}, {city1}\n{email1}",

    "FICHE NAVETTE — Mutation intra-groupe\n\nAgent : {person1}, NIR "
    "{nir1}\nAffectation actuelle : site de {city1}\nNouvelle "
    "affectation : {company1}, {city2}, à compter du {date1}\nVéhicule de "
    "fonction : {plate1}\nIndemnité de mobilité : {amount1}\nContact "
    "RH : {person2_v}, {email1}",
]


def build(seed: int = 7) -> list[dict]:
    factory = PiiFactory(seed=seed)
    rng = random.Random(seed)
    segments = []
    for i, doc in enumerate(DOCS):
        seg = fill_template(doc, factory, rng, ref_label="REF")
        segments.append({"id": f"fictif-{i:03d}", "domain": "fictif-main",
                         "noise": False, **seg})
    return segments


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="data/bench_real_fictif.jsonl")
    args = ap.parse_args()

    segments = build(args.seed)
    with open(args.out, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write(json.dumps(seg, ensure_ascii=False) + "\n")
    n_ent = sum(len(s["entities"]) for s in segments)
    print(f"{len(segments)} documents, {n_ent} entites -> {args.out}")


if __name__ == "__main__":
    main()

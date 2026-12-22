# -*- coding: utf-8 -*-
"""Regenere engine/ruby/detect_cases.json : les vecteurs de parite Ruby/Python.

Les 15 cas precedents ne couvraient aucun des motifs ajoutes le 31/07, si
bien que la suite restait verte alors que le portage Ruby etait reellement
desynchronise. Un test vert qui ne teste rien est pire qu'un test rouge.

Textes entierement synthetiques : ce fichier est versionne, il ne doit
contenir aucune donnee client.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.detect.regex_layer import detect  # noqa: E402

TEXTES = [
    # --- montants : devise en tete, en queue, echelles, fourchettes
    "Facture de 1 250,00 € HT pour la prestation.",
    "Le devis monte a 30K€ et l'enveloppe totale a 847 M€.",
    "Abonnement CHF 49.- par utilisateur, soit CHF 8'450 sur l'annee.",
    "Budget compris entre 20 a 30 k€ selon le perimetre.",
    "Fourchette 1 600-1 700 € pour la version longue.",
    "Tarif CHF 49/mois, sans engagement.",
    "Levee de 6,4 Millions annoncee ce matin.",
    "Solde du compte : 0,105 € apres arrondi.",
    "Montant total 200.00 sur la ligne de facture.",
    "Reglement de 261,99 EUR effectue hier.",
    "Le prix affiche est de 5000 € HT, pas 5000 tout court.",
    # --- dates
    "Rendez-vous le 17 juin pour la revue de projet.",
    "On se cale courant juillet, avant la fermeture.",
    "Le contrat court depuis 2025 et jusqu'en 2026.",
    "Reunion du 12/07 confirmee par le client.",
    "Signature le 31 mai 2026 chez le notaire.",
    "Seminaire du 3-6 avril a Lyon.",
    "Le dossier 2025-0042 a ete ouvert en 2025.",
    "Echeance au 01/09, relance prevue le 15/09.",
    "Livraison prevue lundi 20 juillet 2026 au plus tard.",
    # --- URL
    "Voir app.exemple-metier.fr pour la demonstration.",
    "La console est sur console.fournisseur.ai/chat, acces restreint.",
    "Documentation complete : https://docs.exemple.fr/guide/installation",
    "Ancien site www.exemple-ancien.com toujours en ligne.",
    "Le fichier rapport.pdf est joint, ainsi que archive.tar.gz.",
    # --- telephones
    "Joignable au 06 12 34 56 78 en journee.",
    "Numero international (+33) 6 30 00 77 92 pour l'etranger.",
    "Ligne belge + 32 2 808 66 05 pour le support.",
    "Contact US : 954-765-6254 aux heures ouvrees.",
    "Standard au +33 1 87 40 49 32 poste 12.",
    # --- adresses France
    "Locaux au 33, rue de Labbe a Paris.",
    "Siege social : 7 avenue Luce Marchal, 75011 Paris.",
    "Bureaux au 28 / 32 Boulevard de Grenelle.",
    "Livrer au Batiment 430, entree principale.",
    "Adresse postale : BP 12045 CEDEX 3.",
    # --- adresses internationales
    "Notre antenne suisse : Rue Galilee 4, CP 418.",
    "Bureau de Miami : 2875 NE 191st Street, Suite # 600.",
    "Correspondance a Londres, W1B 3HH, Royaume-Uni.",
    "Filiale a Austin TX 78701 depuis janvier.",
    # --- identifiants a checksum
    # valeurs a checksum VALIDE, tirees des generateurs du projet : un
    # numero invente est rejete par le validateur et ne teste donc rien
    "IBAN du compte : FR7682113815635002643542726 pour le virement.",
    "Numero SIRET 316 053 057 04008 pour la facturation.",
    "TVA intracommunautaire FR18 889076394 sur la facture.",
    "SIREN 504 622 184 enregistre au RCS.",
    "Carte 5103 4346 0513 9498 refusee par la banque.",
    "NIR 1 28 11 82 597 971 66 du dossier salarie.",
    "Section AB n° 42 au cadastre communal.",
    "User-Agent Mozilla/5.0 (Windows NT 10.0; Win64; x64) build/512 releve.",
    "Adresse IPv6 2001:0db8:85a3:0000:0000:8a2e:0370:7334 attribuee.",
    # --- formats forts
    "Ecrire a contact@exemple-metier.fr pour toute question.",
    "Vehicule immatricule AB-123-CD gare devant.",
    "Serveur en 192.168.1.254 sur le reseau interne.",
    "Adresse MAC 3C:22:FB:1A:2B:3C relevee sur le switch.",
    "Reference technique 5b2a63ad-6fe0-4d5b-9079-315bf821a4cb.",
    # --- secrets
    "Le mot de passe est Tr0ubadour-2026 pour la recette.",
    "Cle Stripe pk_live_51HxYzAbCdEfGhIjKlMnOpQr a revoquer.",
    "Token github ghp_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789 expose.",
    "Cle AWS AKIAIOSFODNN7EXAMPLE a revoquer immediatement.",
    # --- societes
    "Denomination sociale : Ateliers Reunis du Nord",
    "Contrat signe avec MENUISERIE DUVAL SARL le mois dernier.",
    "Prestataire retenu : EXEMPLE-METIER.FR pour l'hebergement.",
    # --- references et contextes faibles
    "Votre numero de dossier 4457821 est actif.",
    "Affaire RG 22/04519 devant le tribunal.",
    "Le candidat a 42 ans et vit en region.",
    # --- pieges : ne doivent PAS declencher
    "La version 2.14 corrige le bug de calcul.",
    "Il reste 200 tickets ouverts sur le tracker.",
    "Le ratio est de 2/3 sur cet echantillon.",
    "Section 3 du document, paragraphe 12.",
    # --- combinaisons realistes
    "Bonjour, la facture de 1 250,00 € est due le 31/08. "
    "Contact : compta@exemple-metier.fr ou 01 45 67 89 10.",
    "Suite a notre echange du 17 juin, je confirme le budget de 25 k€ "
    "pour la brique 2, livrable courant juillet.",
    "Nos bureaux : 12-14 rue des Lilas, 69003 Lyon. "
    "Standard 04 78 12 34 56, site www.exemple-lyon.fr",
]


def main():
    cas = []
    for i, texte in enumerate(TEXTES, 1):
        spans = detect(texte)
        cas.append({
            "id": f"cas-{i:03d}",
            "text": texte,
            "spans": [[s["type"], s["value"]] for s in spans],
        })
    chemin = Path(__file__).resolve().parent / "detect_cases.json"
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(cas, f, ensure_ascii=False, indent=1)
    total = sum(len(c["spans"]) for c in cas)
    types = sorted({s[0] for c in cas for s in c["spans"]})
    print(f"{len(cas)} cas, {total} spans, {len(types)} types : {', '.join(types)}")


if __name__ == "__main__":
    main()

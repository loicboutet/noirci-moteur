"""Outils et plateformes grand public : hors perimetre de masquage.

Decision produit (2026-07-31, Loic) : masquer « Zoom », « Excel » ou
« Stripe » ne protege personne et rend le texte inutilisable. Le type
COMPANY est reserve aux organisations qui IDENTIFIENT quelqu'un : societe
cliente, fournisseur nomme, cabinet, employeur.

Ces valeurs sortent donc du gold ET des predictions. Un client qui veut les
masquer quand meme le fera par politique (types= dans pseudonymize).
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

LISTE = Path(__file__).resolve().parents[2] / "data" / "tools_grand_public.txt"


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


@lru_cache(maxsize=1)
def _set():
    if not LISTE.exists():
        return set()
    return {_norm(l) for l in LISTE.read_text(encoding="utf-8").splitlines() if l.strip()}


def est_outil(valeur: str) -> bool:
    """Vrai si la valeur designe un outil/plateforme grand public."""
    v = _norm(valeur)
    if not v:
        return False
    if v in _set():
        return True
    # "5000.dev" ou "stripe.com" : le nom de domaine d'un outil connu
    racine = v.split(" ")[0]
    return racine in _set() and len(v.split()) <= 2


# --- ce qui ne peut pas etre une donnee (retour de Loic, 23/12/2026) --------
#
# La v15 fuit moins que la v14 parce qu'elle masque plus large : heures,
# durees, « vendredi », « HT », minutages de reunion. Sur cent vrais documents,
# pres d'un quart du texte masque l'etait pour rien. Ces motifs decrivent la
# valeur ENTIERE ; une valeur qui porte autre chose (« le 8 », « jeudi 5 »,
# « 50 ») reste masquee : dans le doute on masque.
_JOUR = (r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|lun|mar|mer|jeu|ven|sam|dim|"
         r"monday|tuesday|wednesday|thursday|friday|saturday|sunday)\.?")
_HEURE = (r"\d{1,2} ?(?:heures?|h|:) ?(?:[0-5]\d)?(?::[0-5]\d)?(?: ?(?:am|pm))?|\d{1,2} ?(?:am|pm)")
_COMBIEN = (r"\d{1,3}(?:[.,/]\d{1,2})?|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|quinze|"
            r"vingt|trente|quelques|plusieurs")
_UNITE = (r"ans?|ann[ée]es?|mois|semaines?|jours? ouvr[ée]s?|jours?|heures?|minutes?|min|mn|secondes?|"
          r"sec|d[ée]cennies?|si[èe]cles?|trimestres?|years?|months?|weeks?|days?|hours?|seconds?")
_MOMENT = (r"matin[ée]es?|matins?|midi|apr[èe]s[- ]midi|soir[ée]es?|soirs?|nuits?|minuit|"
           r"aujourd['’]hui|demain|hier|week[- ]?end")
_LIAISON = (r"cette|cet|ces|ce|les|le|la|l|il|y|ya|dans|depuis|pendant|vers|entre|des|de|du|d|[àa]|"
            r"et|ou|au|en|at|am|pm|mi|d[ée]but|fin|courant|prochaine?s?|derni[èe]re?s?|pr[ée]c[ée]dente?s?|suivante?s?|premi[èe]re?|quinzaine")
# rang dans un planning : « T1 », « Mois 1-2 », « semaine 42 »
_RANG = r"(?:[tqs]|(?:mois|semaine|jour|ann[ée]e|trimestre)s? ?)\d{1,2}(?: ?[àa/–-] ?\d{1,2})?"
_ENTRE = r"[\s,;'’–—-]"
_BORD = r"[\s.,;:()«»\"'’+–—-]*"

# un pays, un continent ou une grande region n'identifie personne. Absents
# expres : ceux qui sont aussi une ville (Luxembourg, Monaco, Singapour, Djibouti).
_PAYS = (r"france(?: m[ée]tropolitaine)?|allemagne|espagne|italie|belgique|suisse|royaume[ -]uni|grande[ -]bretagne|"
         r"angleterre|[ée]cosse|pays de galles|irlande|portugal|pays[ -]bas|hollande|autriche|pologne|russie|ukraine|"
         r"gr[èe]ce|turquie|su[èe]de|norv[èe]ge|danemark|finlande|islande|hongrie|roumanie|bulgarie|serbie|croatie|"
         r"slov[ée]nie|slovaquie|tch[ée]quie|r[ée]publique tch[èe]que|bosnie|albanie|mac[ée]doine|moldavie|"
         r"bi[ée]lorussie|estonie|lettonie|lituanie|chypre|canada|qu[ée]bec|ontario|[ée]tats[ -]unis(?: d['’]am[ée]rique)?|"
         r"u\.?s\.?a\.?|mexique|br[ée]sil|argentine|chili|p[ée]rou|colombie|venezuela|[ée]quateur|bolivie|uruguay|paraguay|"
         r"cuba|ha[ïi]ti|chine|japon|inde|cor[ée]e(?: du (?:sud|nord))?|vietnam|tha[ïi]lande|indon[ée]sie|malaisie|"
         r"philippines|ta[ïi]wan|cambodge|laos|birmanie|mongolie|pakistan|bangladesh|n[ée]pal|sri lanka|afghanistan|"
         r"kazakhstan|g[ée]orgie|arm[ée]nie|azerba[ïi]djan|iran|irak|isra[ëe]l|palestine|syrie|liban|jordanie|"
         r"arabie saoudite|[ée]mirats(?: arabes unis)?|qatar|y[ée]men|australie|nouvelle[ -]z[ée]lande|maroc|"
         r"alg[ée]rie|tunisie|libye|[ée]gypte|soudan|mauritanie|mali|s[ée]n[ée]gal|gambie|guin[ée]e|"
         r"c[ôo]te d['’]ivoire|burkina[ -]faso|ghana|togo|b[ée]nin|niger|nig[ée]ria|cameroun|tchad|gabon|congo|rwanda|"
         r"burundi|ouganda|kenya|tanzanie|[ée]thiopie|somalie|angola|mozambique|madagascar|zambie|zimbabwe|"
         r"afrique(?: du sud)?|europe|asie|am[ée]rique(?: (?:du (?:nord|sud)|latine|centrale))?|oc[ée]anie|maghreb|"
         r"union europ[ée]enne|antilles|guadeloupe|martinique|guyane|bretagne|normandie|alsace|lorraine|bourgogne|"
         r"aquitaine|nouvelle[ -]aquitaine|occitanie|auvergne|limousin|picardie|corse|provence|[îi]le[ -]de[ -]france|"
         r"hauts[ -]de[ -]france|grand[ -]est|pays de la loire|centre[ -]val de loire|bourgogne[ -]franche[ -]comt[ée]|"
         r"franche[ -]comt[ée]|auvergne[ -]rh[ôo]ne[ -]alpes|rh[ôo]ne[ -]alpes|paca|"
         r"provence[ -]alpes[ -]c[ôo]te d['’]azur")
_LIEU_VAGUE = re.compile(rf"^{_BORD}(?:(?:en|au|aux|la|le|les|l['’]|de|du|des|d['’]|et)[\s]*)*(?:{_PAYS})"
                         rf"(?:(?:[\s,;/]+|\s+(?:et|ou)\s+)(?:(?:la|le|les|l['’]|au|en)[\s]*)?(?:{_PAYS}))*{_BORD}$", re.IGNORECASE)

INVRAISEMBLABLES = {
    "CITY": _LIEU_VAGUE,
    "ADDRESS": _LIEU_VAGUE,
    # heure, duree, jour ou moment seuls : aucun jour du calendrier
    "DATE": re.compile(
        rf"^{_BORD}(?:(?:{_RANG}|{_JOUR}|{_HEURE}|(?:{_COMBIEN})[ -]?(?:{_UNITE})|{_UNITE}|{_MOMENT}|{_LIAISON})"
        rf"(?:{_ENTRE}+|(?={_BORD}$)))+{_BORD}$", re.IGNORECASE),
    # ni chiffre ni devise (« HT », « /mois »), un taux, un effectif
    "AMOUNT": re.compile(
        r"^(?:(?![\s\S]*(?:euro|dollar|franc|livre|centime|[€$£]))[^\d]*"
        r"|\d[\d., ]*(?:%|(?:[àa] \d+ )?(?:salari[ée]s?|personnes?|employ[ée]s?|collaborateurs?)))$",
        re.IGNORECASE),
    # une adresse web porte un point, une barre ou un deux-points
    "URL": re.compile(r"^[^\d.:/@_-]*$"),
    # « image001.png@01D8C864.EE3BF060 » : l'image d'une signature
    "EMAIL": re.compile(r"^image\d+\.(?:png|jpe?g|gif)@[0-9A-F]+(?:\.[0-9A-F]+)*$", re.IGNORECASE),
    # « 00:33:09 » : le minutage d'un enregistrement
    "IP": re.compile(r"^\d{1,2}(?::[0-5]\d){1,2}$"),
    "IPV6": re.compile(r"^\d{1,2}(?::[0-5]\d){1,2}$"),
    "MAC": re.compile(r"^\d{1,2}(?::[0-5]\d){1,2}$"),
}

# Mots courants, sigles et techniques que le modele prend pour des societes.
# Compares a la valeur ENTIERE : « API » sort, « API Restauration » reste. Pas
# de forme juridique : « Societe » peut etre le bord de « Societe Untel ».
MOTS_COURANTS = frozenset(m.strip() for m in """
api, app, apps, ia, ai, iot, mcp, ux, ui, rh, dsi, codir, comex, sav, crm, erp, kpi, seo, sea,
saas, b2b, b2c, cv, pme, tpe, eti, ht, ttc, tva, rgpd, csv, json, html, css, sql, http, https,
url, post, get, faq, cgv, cgu, usb, wifi, gps, sms, autres, maison, maisons, boite, summary, resume,
architecture, migrations, reunion, introduction, conclusion, annexe, annexes, contexte,
objectifs, planning, budget, rails, ruby, ruby on rails, python, java, javascript, typescript,
php, laravel, django, symfony, react, react native, node js, next js, vue js, angular, flutter,
kotlin, swift, mysql, postgresql, postgres, sqlite, redis, mongodb, mariadb, kubernetes,
terraform, nginx, progressive web app, power bi, tableau, snowflake, databricks, bigquery,
metabase, looker, heroku, vercel, netlify, cloudflare, supabase, firebase, sentry, grafana,
datadog, jenkins, drive, meet, chat gpt, deepl, grammarly, fireflies, leexi, otter ai, webex,
skype, pinterest, reddit, twitch, we transfer, codex, autocad, revit, sketchup,
filemaker, cac 40, restaurant, hotel, magasin, store, grossiste, fournisseur, client
""".split(","))
SEPARATEUR_OUTILS = re.compile(r",|/|&|\bet\b")


def invraisemblable(span: dict) -> bool:
    """Vrai si la valeur ne peut pas etre une donnee du type annonce."""
    v, etype = span["value"], span["type"]
    motif = INVRAISEMBLABLES.get(etype)
    if motif and motif.search(v):
        return True
    if etype == "COMPANY" and _norm(v) in MOTS_COURANTS:
        return True
    if etype in ("COMPANY", "URL"):
        # « Outlook, Teams, Copilot » : une liste d'outils n'est pas un nom
        noms = [n for n in SEPARATEUR_OUTILS.split(v) if n.strip()]
        return len(noms) > 1 and all(est_outil(n) or _norm(n) in MOTS_COURANTS for n in noms)
    return False


def filtrer(spans: list[dict]) -> list[dict]:
    """Retire les outils grand public et ce qui ne peut pas etre une donnee."""
    return [s for s in spans
            if not (s["type"] == "COMPANY" and est_outil(s["value"]))
            and not invraisemblable(s)]

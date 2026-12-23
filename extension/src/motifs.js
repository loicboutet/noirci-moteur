// FICHIER GENERE par generer_motifs.py depuis bench/detect/ : ne pas editer.
const NoirciMotifs = {
 "fenetreContexte": 30,
 "regex": [
  [
   "IBAN",
   "\\b[A-Z]{2}\\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\\b",
   false,
   null
  ],
  [
   "NIR",
   "\\b[12](?: ?\\d{2}){2} ?(?:\\d{2}|2A|2B)(?: ?\\d{3}){2} ?\\d{2}\\b",
   false,
   null
  ],
  [
   "SIRET",
   "\\b\\d{3} ?\\d{3} ?\\d{3} ?\\d{5}\\b",
   false,
   null
  ],
  [
   "TVA",
   "\\bFR ?\\d{2} ?\\d{3} ?\\d{3} ?\\d{3}\\b",
   false,
   null
  ],
  [
   "SIREN",
   "\\b\\d{3} ?\\d{3} ?\\d{3}\\b",
   false,
   null
  ],
  [
   "CARD",
   "\\b\\d{4}(?: ?\\d{4}){3}\\b",
   false,
   null
  ],
  [
   "EMAIL",
   "\\b[\\w.+-]+@[\\w-]+\\.[\\w.]{1,10}\\b",
   false,
   null
  ],
  [
   "PLATE",
   "\\b[A-Z]{2}-\\d{3}-[A-Z]{2}\\b",
   true,
   null
  ],
  [
   "CADASTRE",
   "\\bsection [A-Z]{1,2} n\u00b0 ?\\d{1,3}\\b",
   true,
   null
  ],
  [
   "ADDRESS",
   "\\b(?:CS|BP|TSA|CEDEX) ?\\d{2,6}\\b",
   false,
   null
  ],
  [
   "IP",
   "\\b(?:\\d{1,3}\\.){3}\\d{1,3}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "(?:\\+33|0033) ?[1-9](?:[ .]?\\d{2}){4}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "\\b0[1-9](?:[ .]\\d{2}){4}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "\\+ ?\\d{2,3} ?\\(0\\) ?\\d(?:[ .]?\\d{2,3}){3,5}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "\\+ ?\\d{2,3}(?:[ .]?\\d{2,3}){4,6}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "\\+ ?\\d{2,3} ?\\d(?:[ .]?\\d{2}){4}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "\\+ ?\\d{2,3}(?:[ .]\\d{2,4}){3,5}\\b",
   false,
   null
  ],
  [
   "URL",
   "\\bhttps?://[^\\s<>\\\"')\\]]+",
   false,
   null
  ],
  [
   "URL",
   "\\bwww\\.[\\w.-]+\\.[a-z]{2,6}\\b",
   true,
   null
  ],
  [
   "URL",
   "\\b(?<![@\\w.])[a-z0-9][a-z0-9-]*(?:\\.[a-z0-9][a-z0-9-]*)*\\.(?:fr|com|net|org|io|dev|app|eu|be|ch|lu|ca|ai|co|me|tech|cloud|info|biz|shop|store|agency|studio|solutions|consulting)\\b(?:/[^\\s<>\\\"')\\]]*[^\\s<>\\\"')\\].,;:!?])?",
   true,
   null
  ],
  [
   "PHONE",
   "\\(\\+ ?\\d{1,3}\\) ?\\d(?:[ .]?\\d{2,3}){3,5}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "\\b\\d{3}-\\d{3}-\\d{4}\\b",
   false,
   null
  ],
  [
   "PHONE",
   "\\+ ?\\d{2,3}(?: \\d{1,4}){3,6}\\b",
   false,
   null
  ],
  [
   "REF",
   "\\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\b",
   true,
   null
  ],
  [
   "DATE",
   "\\b\\d{1,2}[/.]\\d{1,2}[/.]\\d{2,4}\\b",
   false,
   null
  ],
  [
   "DATE",
   "\\b\\d{1,2}/\\d{1,2}\\b",
   false,
   null
  ],
  [
   "DATE",
   "\\b\\d{1,2}\\.\\d{1,2}\\b",
   false,
   "\\ble\\b|\\bdu\\b|\\bau\\b|\\bd\u00e8s\\b|avant|depuis|jusqu"
  ],
  [
   "DATE",
   "\\b(?:19|20)\\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\\d|3[01])(?:T\\d{2}:\\d{2}(?::\\d{2}(?:\\.\\d{1,6})?)?(?:Z|[+-]\\d{2}:?\\d{2})?)?(?![\\w-])",
   false,
   null
  ],
  [
   "DATE",
   "\\b\\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \\d{4}\\b",
   true,
   null
  ],
  [
   "DATE",
   "\\b(?:janvier|f\u00e9vrier|fevrier|mars|avril|mai|juin|juillet|ao\u00fbt|aout|septembre|octobre|novembre|d\u00e9cembre|decembre) \\d{4}\\b",
   true,
   null
  ],
  [
   "DATE",
   "\\b(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche) \\d{1,2}(?: (?:janvier|f\u00e9vrier|fevrier|mars|avril|mai|juin|juillet|ao\u00fbt|aout|septembre|octobre|novembre|d\u00e9cembre|decembre))?\\b",
   true,
   null
  ],
  [
   "DATE",
   "\\b\\d{1,2}(?:er)? (?:janvier|f\u00e9vrier|fevrier|mars|avril|mai|juin|juillet|ao\u00fbt|aout|septembre|octobre|novembre|d\u00e9cembre|decembre) \\d{4}\\b",
   true,
   null
  ],
  [
   "DATE",
   "\\b\\d{1,2}(?:er)? (?:janvier|f\u00e9vrier|fevrier|mars|avril|mai|juin|juillet|ao\u00fbt|aout|septembre|octobre|novembre|d\u00e9cembre|decembre)\\b",
   true,
   null
  ],
  [
   "DATE",
   "\\b\\d{1,2} ?[-\u2013\u2014] ?\\d{1,2} (?:janvier|f\u00e9vrier|fevrier|mars|avril|mai|juin|juillet|ao\u00fbt|aout|septembre|octobre|novembre|d\u00e9cembre|decembre)\\b",
   true,
   null
  ],
  [
   "DATE",
   "\\b(?:janvier|f\u00e9vrier|fevrier|mars|avril|mai|juin|juillet|ao\u00fbt|aout|septembre|octobre|novembre|d\u00e9cembre|decembre)\\b",
   true,
   null
  ],
  [
   "DATE",
   "(?<![-/\\w])(?:19|20)\\d{2}(?![-/\\d])",
   false,
   null
  ],
  [
   "AMOUNT",
   "(?<![^\\W\\d_])(?:\u20ac|euros?\\b|EUR\\b|CHF\\b|\\$|USD\\b|\u00a3|GBP\\b)\\s?-?\\s?(?:\\d{1,3}(?:[ .'\u202f]\\d{3})+|\\d+|X(?!\\w))(?:[.,]\\d{1,3}|\\.-{1,2})?(?:\\s?(?:[kKmM]|[Mm]illions?|[Mm]illiards?))?",
   true,
   null
  ],
  [
   "AMOUNT",
   "\\b(?:\\d{1,3}(?:[ .'\u202f]\\d{3})+|\\d+)(?:[.,]\\d{1,3})?(?:\\s?(?:[kKmM]|[Mm]illions?|[Mm]illiards?))?\\s?(?:\u20ac|euros?\\b|EUR\\b|CHF\\b|\\$|USD\\b|\u00a3|GBP\\b)",
   true,
   null
  ],
  [
   "AMOUNT",
   "\\b(?:\\d{1,3}(?:[ .'\u202f]\\d{3})+|\\d+)(?:[.,]\\d{1,2})?(?:\\s?(?:[kKmM]|[Mm]illions?|[Mm]illiards?))?\\s?(?:a|\u00e0|-|\u2013|\u2014|et)\\s?(?:\\d{1,3}(?:[ .'\u202f]\\d{3})+|\\d+)(?:[.,]\\d{1,2})?(?:\\s?(?:[kKmM]|[Mm]illions?|[Mm]illiards?))?\\s?(?:\u20ac|euros?\\b|EUR\\b|CHF\\b|\\$|USD\\b|\u00a3|GBP\\b)",
   true,
   null
  ],
  [
   "AMOUNT",
   "(?<![^\\W\\d_])(?:\u20ac|euros?\\b|EUR\\b|CHF\\b|\\$|USD\\b|\u00a3|GBP\\b)\\s?(?:\\d{1,3}(?:[ .'\u202f]\\d{3})+|\\d+)(?:[.,]\\d{1,3})?\\s?/\\s?(?:mois|an|jour|semaine|h|heure|utilisateur|poste)\\b",
   true,
   null
  ],
  [
   "AMOUNT",
   "\\b\\d{1,3}(?:[.,]\\d{1,3})? ?(?:[Mm]illions?|[Mm]illiards?)\\b",
   false,
   null
  ],
  [
   "AMOUNT",
   "\\b\\d{1,3}(?:[ .']\\d{3})*[.,]\\d{2}\\b",
   false,
   "montant|prix|total|facture|co[u\u00fb]t|tarif|solde|HT\\b|TTC\\b|honoraires|acompte|remise|net\\b|TVA\\b|\\bpar mois\\b|\\bmensuel"
  ],
  [
   "ADDRESS",
   "\\b(?:[Bb][\u00e2a\u00c2A]timent|B[\u00c2A]TIMENT|[Bb][\u00e2a]t\\.?|B[\u00c2A]T\\.?|[Ee]scalier|ESCALIER|[Hh]all|HALL|[Ll]ot|LOT)(?: ?\\d{1,4}[A-Za-z]?| [A-Z]\\d{0,3})\\b",
   false,
   null
  ],
  [
   "ADDRESS",
   "\\b(?:[Ii]mmeuble|IMMEUBLE|[Rr][\u00e9e]sidence|R[\u00c9E]SIDENCE) [A-Z\u00c0-\u00de][\\w-]{0,12}\\b",
   false,
   null
  ],
  [
   "ADDRESS",
   "(?<!\\ben )\\b(?:rue|avenue|av\\.|boulevard|bd\\.?|chemin|impasse|all[\u00e9e]e|place|route|quai|cours|square|villa|passage|sentier|faubourg)\\s+[A-Z\u00c0-\u00de][\\w\u00c0-\u00ff'\u2019-]*(?:[ -](?:de|du|des|la|le)|[ -][A-Z\u00c0-\u00de][\\w\u00c0-\u00ff'\u2019-]*)*\\s+\\d{1,4}[a-zA-Z]?\\b",
   true,
   null
  ],
  [
   "ADDRESS",
   "\\b\\d{1,4}\\s?[/-]\\s?\\d{1,4}(?:,)? (?:rue|avenue|av\\.|boulevard|bd\\.?|chemin|impasse|all[\u00e9e]e|place|route|quai|cours|square|villa|passage|sentier|faubourg)\\b[^\\n,;]{0,40}",
   true,
   null
  ],
  [
   "ADDRESS",
   "\\b(?:CP|BP|Case postale|Bo[\u00eei]te postale)\\s?\\d{1,5}\\b",
   true,
   null
  ],
  [
   "ADDRESS",
   "\\b[A-Z]{1,2}\\d[A-Z\\d]? ?\\d[A-Z]{2}\\b",
   false,
   null
  ],
  [
   "ADDRESS",
   "\\b(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC) \\d{5}(?:-\\d{4})?\\b",
   false,
   null
  ],
  [
   "ADDRESS",
   "\\b\\d{1,5} (?:[NSEW]{1,2} )?[\\w'-]+(?:st|nd|rd|th)? (?:Street|St\\.?|Avenue|Ave\\.?|Road|Rd\\.?|Drive|Dr\\.?|Lane|Ln\\.?|Boulevard|Blvd\\.?|Way|Court|Ct\\.?|Place|Pl\\.?)(?!\\w)(?:,? (?:Suite|Ste\\.?|Apt\\.?|Unit|Floor|Fl\\.?) ?#? ?[\\w-]+)?",
   true,
   null
  ],
  [
   "ADDRESS",
   "\\b(?:\\d{1,4}(?:-\\d{1,4})?\\s?(?i:bis|ter)?\\s*,?\\s+)?(?i:rue|avenue|av\\.|boulevard|bd|chemin|impasse|all[\u00e9e]e|place|quai|route|cours|square|passage|sente|villa|hameau|faubourg|lotissement|r[\u00e9e]sidence)\\s+(?:de\\s+la\\s+|de\\s+l[\u2019']\\s?|du\\s+|des\\s+|de\\s+|d[\u2019']\\s?|la\\s+|le\\s+|les\\s+)?[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*(?:\\s+(?:de\\s+la\\s+|de\\s+l[\u2019']\\s?|du\\s+|des\\s+|de\\s+|d[\u2019']\\s?|la\\s+|le\\s+|les\\s+)?[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*){0,3}",
   false,
   null
  ],
  [
   "ADDRESS",
   "(?i:lieu-dit)\\s+(?:de\\s+la\\s+|de\\s+l[\u2019']\\s?|du\\s+|des\\s+|de\\s+|d[\u2019']\\s?|la\\s+|le\\s+|les\\s+)?[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*(?:\\s+(?:de\\s+la\\s+|de\\s+l[\u2019']\\s?|du\\s+|des\\s+|de\\s+|d[\u2019']\\s?|la\\s+|le\\s+|les\\s+)?[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*){0,3}",
   false,
   null
  ],
  [
   "ADDRESS",
   "\\b\\d{1,4},? ?(?i:grande rue)\\b",
   false,
   null
  ],
  [
   "ADDRESS",
   "\\b\\d{1,4}(?: ?bis| ?ter)?(?: [A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*| (?:de\\s+la\\s+|de\\s+l[\u2019']\\s?|du\\s+|des\\s+|de\\s+|d[\u2019']\\s?|la\\s+|le\\s+|les\\s+)){1,4}",
   false,
   "si\u00e8ge social|si[e\u00e8]ge\\b|demeurant|domicili|adresse|r[e\u00e9]sidant|\\bsis(?:e)?\\b|habite|logement|\\bbien\\b|\\bau\\b|livr|exp[e\u00e9]di"
  ],
  [
   "COMPANY",
   "(?i:(?:d\u00e9nomination|denomination|raison sociale)(?:\\s+sociale)?\\s*:\\s*)([^\\n]{2,60}?)(?=\\.(?:\\s|$)|,|\\n|$)",
   false,
   null
  ],
  [
   "COMPANY",
   "\\b[A-Z\u00c0-\u00d6\u00d8-\u00de][A-Z\u00c0-\u00d6\u00d8-\u00de0-9-]{2,}\\.(?:FR|COM)\\b",
   false,
   null
  ],
  [
   "COMPANY",
   "\\b(?:[A-Z\u00c0-\u00d6\u00d8-\u00de][A-Z\u00c0-\u00d6\u00d8-\u00de0-9&'-]{1,} |[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]* ){1,4}(?:S\\.A\\.S\\.U?|S\\.A\\.R\\.L\\.|S\\.A\\.|SARL|SASU|SAS|SA|SCI|EURL|SNC|SELARL)(?!\\w)",
   false,
   null
  ],
  [
   "COMPANY",
   "\\b(?!(?:SIREN|SIRET|RCS|TVA|IBAN|NIR|BIC|URSSAF|DREETS|CSE)\\b)[A-Z\u00c0-\u00d6\u00d8-\u00de][A-Z\u00c0-\u00d6\u00d8-\u00de0-9&'-]{1,}(?: [A-Z\u00c0-\u00d6\u00d8-\u00de][A-Z\u00c0-\u00d6\u00d8-\u00de0-9&'-]{1,}){0,3}",
   false,
   "soci[e\u00e9]t[e\u00e9]|agence|entreprise|[e\u00e9]tablissements?|maison|cabinet|\\bchez\\b|\\bst[e\u00e9]\\b"
  ],
  [
   "COMPANY",
   "\\b([A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*(?: [A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*){0,3}|[A-Z\u00c0-\u00d6\u00d8-\u00de][A-Z\u00c0-\u00d6\u00d8-\u00de0-9&'-]{1,}(?: [A-Z\u00c0-\u00d6\u00d8-\u00de][A-Z\u00c0-\u00d6\u00d8-\u00de0-9&'-]{1,}){0,3})(?=, soci[e\u00e9]t[e\u00e9] (?:par|\u00e0|a|anonyme|civile|en))",
   false,
   null
  ],
  [
   "ADDRESS",
   "\\b(?:0[1-9]|[1-9]\\d)\\d{3}[ ][A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*(?:[- ][A-Z\u00c0-\u00d6\u00d8-\u00de][\\w'\u2019-]*){0,2}",
   false,
   null
  ],
  [
   "ADDRESS",
   "\\b(?:0[1-9]|[1-9]\\d)\\d{3}(?=\\s*(?:$|\\n|[|/,-]))",
   false,
   "adresse|si[e\u00e8]ge|bureaux?|agence|site|locaux|cedex|\\bCS\\b|\\bBP\\b|rue|avenue|boulevard|chemin|place|route|\\|"
  ],
  [
   "SECRET",
   "(?i:(?:mot de passe|passe|password|pwd|pass|secret|token|api[_ -]?key|cl[e\u00e9] api|client[_ -]?secret|passphrase)\\s*(?:est|:|=)\\s*)[\\\"']?([^\\s\\\"'<>,;]{6,80})",
   false,
   null
  ],
  [
   "USERAGENT",
   "Mozilla/\\d[^\\n]{10,200}",
   false,
   null
  ],
  [
   "USERAGENT",
   "\\b(?:curl|Wget|PostmanRuntime|python-requests|okhttp|axios)/[\\d.]+",
   false,
   null
  ],
  [
   "MAC",
   "\\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\\b",
   false,
   null
  ],
  [
   "IPV6",
   "\\b(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}\\b",
   false,
   null
  ],
  [
   "IPV6",
   "\\b(?=[0-9A-Fa-f:]*\\d)(?:[0-9A-Fa-f]{1,4}:){1,6}(?::[0-9A-Fa-f]{1,4}){1,6}\\b",
   false,
   null
  ],
  [
   "SECRET",
   "\\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\\b",
   false,
   null
  ],
  [
   "SECRET",
   "\\bgh[pousr]_[A-Za-z0-9]{30,}\\b",
   false,
   null
  ],
  [
   "SECRET",
   "\\bAKIA[0-9A-Z]{16}\\b",
   false,
   null
  ],
  [
   "SECRET",
   "\\bASIA[0-9A-Z]{16}\\b",
   false,
   null
  ],
  [
   "SECRET",
   "\\beyJ[A-Za-z0-9_-]{10,}\\.[A-Za-z0-9_-]{10,}\\.[A-Za-z0-9_-]{10,}\\b",
   false,
   null
  ],
  [
   "SECRET",
   "\\b[0-9a-f]{32,64}\\b",
   false,
   "cl[e\u00e9]|key|token|secret|hash|signature|empreinte|md5|sha"
  ],
  [
   "AGE",
   "\\b\\d{1,3} ans\\b",
   false,
   "[a\u00e2]g[e\u00e9]|ann[e\u00e9]es|naissance|salari|candidat|patient|enfant|\\best\\b|\\ba\\b"
  ],
  [
   "AGE",
   "(?i:[a\u00e2]ge\\s*(?::|est de)\\s*)(\\d{1,3})\\b",
   false,
   null
  ],
  [
   "ACCOUNT",
   "(?i:(?:compte|account)\\s*(?:bancaire\\s*)?(?:n\u00b0|no|num[e\u00e9]ro|#|:)\\s*)([0-9]{6,17})",
   false,
   null
  ],
  [
   "PHONE",
   "\\b0[1-9]\\d{8}\\b",
   false,
   "t[e\u00e9]l|portable|mobile|fixe|appel|joign|rappel|contact|num[e\u00e9]ro|\\bau\\b"
  ],
  [
   "REF",
   "\\b\\d{4,8}\\b",
   false,
   "matricule|police|contrat|dossier|r[e\u00e9]f[e\u00e9]rence|r[e\u00e9]f\\.|abonn|adh[e\u00e9]rent|client|sinistre|avenant"
  ],
  [
   "RG",
   "\\b\\d{2}/\\d{5}\\b",
   false,
   "\\bRG\\b|r[o\u00f4]le|r[e\u00e9]pertoire|dossier|tribunal|jugement|instance|enr[o\u00f4]l|audience|greffe|affaire|contentieux"
  ],
  [
   "PLATE",
   "\\b\\d{3} [A-Z]{3} \\d{2}\\b",
   false,
   "immatricul|v[e\u00e9]hicule|plaque"
  ]
 ],
 "villeContexte": [
  "(?:\\b\u00e0\\b|\\bde\\b|\\bsur\\b|commune|ville|mairie|greffe|tribunal|domicili|demeurant|\\b\\d{5}\\b)\\s*$",
  true
 ],
 "villeCandidat": [
  "\\b[A-Z\u00c0-\u00d6\u00d8-\u00de\u0152][\\w\u00c0-\u00ff\u0153\u0152']*(?:-[\\w\u00c0-\u00ff\u0153\u0152']+|[ ][A-Z\u00c0-\u00d6\u00d8-\u00de\u0152][\\w\u00c0-\u00ff\u0153\u0152']*){0,5}",
  false
 ],
 "villeFenetre": 25,
 "apresMontant": [
  "\\s*(?:\u20ac|EUR\\b|euros?\\b|HT\\b|TTC\\b|k\u20ac|%)",
  false
 ],
 "titres": "(?:M\\.|Mme|Mlle|Me|Dr|Monsieur|Madame|Ma\u00eetre|Maitre)",
 "element": "[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w\u00c0-\u00ff&'\u2019.-]*(?:[ -][A-Z\u00c0-\u00d6\u00d8-\u00de0-9][\\w\u00c0-\u00ff&'\u2019.-]*){0,2}",
 "liste": [
  "[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w\u00c0-\u00ff&'\u2019.-]*(?:[ -][A-Z\u00c0-\u00d6\u00d8-\u00de0-9][\\w\u00c0-\u00ff&'\u2019.-]*){0,2}(?:\\s*,\\s*[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w\u00c0-\u00ff&'\u2019.-]*(?:[ -][A-Z\u00c0-\u00d6\u00d8-\u00de0-9][\\w\u00c0-\u00ff&'\u2019.-]*){0,2})*(?:\\s*,\\s*|\\s+(?:et|ou)\\s+)[A-Z\u00c0-\u00d6\u00d8-\u00de][\\w\u00c0-\u00ff&'\u2019.-]*(?:[ -][A-Z\u00c0-\u00d6\u00d8-\u00de0-9][\\w\u00c0-\u00ff&'\u2019.-]*){0,2}",
  false
 ],
 "separateur": [
  "\\s*,\\s*|\\s+(?:et|ou)\\s+",
  false
 ],
 "motsListe": [
  "aussi",
  "bien",
  "bonjour",
  "bonsoir",
  "cordialement",
  "donc",
  "encore",
  "enfin",
  "ensuite",
  "jamais",
  "madame",
  "mais",
  "merci",
  "monsieur",
  "non",
  "ok",
  "oui",
  "puis",
  "salut",
  "toujours",
  "voila"
 ],
 "casseSuspecte": [
  "\\b[^\\W\\d_]+\\b",
  false
 ],
 "invraisemblables": {
  "DATE": [
   "^[\\s.,;:()\u00ab\u00bb\\\"'\u2019+\u2013\u2014-]*(?:(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|lun|mar|mer|jeu|ven|sam|dim|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\\.?|\\d{1,2} ?(?:heures?|h|:) ?(?:[0-5]\\d)?(?::[0-5]\\d)?(?: ?(?:am|pm))?|\\d{1,2} ?(?:am|pm)|(?:\\d{1,3}(?:[.,/]\\d{1,2})?|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|quinze|vingt|trente|quelques|plusieurs)[ -]?(?:ans?|ann[\u00e9e]es?|mois|semaines?|jours? ouvr[\u00e9e]s?|jours?|heures?|minutes?|min|mn|secondes?|sec|d[\u00e9e]cennies?|si[\u00e8e]cles?|trimestres?|years?|months?|weeks?|days?|hours?|seconds?)|ans?|ann[\u00e9e]es?|mois|semaines?|jours? ouvr[\u00e9e]s?|jours?|heures?|minutes?|min|mn|secondes?|sec|d[\u00e9e]cennies?|si[\u00e8e]cles?|trimestres?|years?|months?|weeks?|days?|hours?|seconds?|matin[\u00e9e]es?|matins?|midi|apr[\u00e8e]s[- ]midi|soir[\u00e9e]es?|soirs?|nuits?|minuit|aujourd['\u2019]hui|demain|hier|week[- ]?end|cette|cet|ces|ce|les|le|la|l|il|y|ya|dans|depuis|pendant|vers|entre|des|de|du|d|[\u00e0a]|et|ou|au|prochaine?s?|derni[\u00e8e]re?s?|pr[\u00e9e]c[\u00e9e]dente?s?|suivante?s?|premi[\u00e8e]re?|quinzaine)(?:[\\s,;'\u2019\u2013\u2014-]+|(?=[\\s.,;:()\u00ab\u00bb\\\"'\u2019+\u2013\u2014-]*$)))+[\\s.,;:()\u00ab\u00bb\\\"'\u2019+\u2013\u2014-]*$",
   true
  ],
  "AMOUNT": [
   "^(?:(?![\\s\\S]*(?:euro|dollar|franc|livre|centime|[\u20ac$\u00a3]))[^\\d]*|\\d[\\d., ]*(?:%|(?:[\u00e0a] \\d+ )?(?:salari[\u00e9e]s?|personnes?|employ[\u00e9e]s?|collaborateurs?)))$",
   true
  ],
  "URL": [
   "^[^\\d.:/@_-]*$",
   false
  ],
  "EMAIL": [
   "^image\\d+\\.(?:png|jpe?g|gif)@[0-9A-F]+(?:\\.[0-9A-F]+)*$",
   true
  ],
  "IP": [
   "^\\d{1,2}(?::[0-5]\\d){1,2}$",
   false
  ],
  "IPV6": [
   "^\\d{1,2}(?::[0-5]\\d){1,2}$",
   false
  ],
  "MAC": [
   "^\\d{1,2}(?::[0-5]\\d){1,2}$",
   false
  ]
 },
 "motsCourants": [
  "ai",
  "angular",
  "annexe",
  "annexes",
  "api",
  "app",
  "apps",
  "architecture",
  "autocad",
  "autres",
  "b2b",
  "b2c",
  "bigquery",
  "boite",
  "budget",
  "cac 40",
  "cgu",
  "cgv",
  "chat gpt",
  "client",
  "cloudflare",
  "codex",
  "codir",
  "comex",
  "conclusion",
  "contexte",
  "crm",
  "css",
  "csv",
  "cv",
  "databricks",
  "datadog",
  "deepl",
  "django",
  "drive",
  "dsi",
  "erp",
  "eti",
  "faq",
  "filemaker",
  "firebase",
  "fireflies",
  "flutter",
  "fournisseur",
  "get",
  "gps",
  "grafana",
  "grammarly",
  "grossiste",
  "heroku",
  "hotel",
  "ht",
  "html",
  "http",
  "https",
  "ia",
  "introduction",
  "iot",
  "java",
  "javascript",
  "jenkins",
  "json",
  "kotlin",
  "kpi",
  "kubernetes",
  "laravel",
  "leexi",
  "looker",
  "magasin",
  "maison",
  "maisons",
  "mariadb",
  "mcp",
  "meet",
  "metabase",
  "migrations",
  "mongodb",
  "mysql",
  "netlify",
  "next js",
  "nginx",
  "node js",
  "objectifs",
  "otter ai",
  "php",
  "pinterest",
  "planning",
  "pme",
  "post",
  "postgres",
  "postgresql",
  "power bi",
  "progressive web app",
  "python",
  "rails",
  "react",
  "react native",
  "reddit",
  "redis",
  "restaurant",
  "resume",
  "reunion",
  "revit",
  "rgpd",
  "rh",
  "ruby",
  "ruby on rails",
  "saas",
  "sav",
  "sea",
  "sentry",
  "seo",
  "sketchup",
  "skype",
  "sms",
  "snowflake",
  "sql",
  "sqlite",
  "store",
  "summary",
  "supabase",
  "swift",
  "symfony",
  "tableau",
  "terraform",
  "tpe",
  "ttc",
  "tva",
  "twitch",
  "typescript",
  "ui",
  "url",
  "usb",
  "ux",
  "vercel",
  "vue js",
  "we transfer",
  "webex",
  "wifi"
 ],
 "separateurOutils": [
  ",|/|&|\\bet\\b",
  false
 ],
 "typesNer": [
  "ACCOUNT",
  "ADDRESS",
  "AMOUNT",
  "CADASTRE",
  "CARD",
  "CITY",
  "COMPANY",
  "DATE",
  "DATE_BIRTH",
  "EMAIL",
  "IBAN",
  "IP",
  "IPV6",
  "MAC",
  "NIR",
  "PERSON",
  "PHONE",
  "PLATE",
  "REF",
  "RG",
  "SECRET",
  "SIREN",
  "SIRET",
  "TVA",
  "URL"
 ],
 "confirmationNer": {},
 "jointures": " ',-./\u00a0\u2019",
 "recouvrement": 64
};
if (typeof module !== "undefined") module.exports = NoirciMotifs;
globalThis.NoirciMotifs = NoirciMotifs;

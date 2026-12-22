"""Silver final : etiquettes du grand modele, normalisees ; les zones vues par
v14 ou bardsai mais pas par lui deviennent IGNORE (ni juste ni faux)."""
import json,re,sys
T="/w/"
CIV=re.compile(r"^(?:M\.|MM\.|Mme|Mmes|Mlle|Mr\.?|Me|Mes|Dr\.?|Pr\.?|Monsieur|Madame|Mademoiselle|Ma[iî]tre|Docteur)\s+")
ORG=re.compile(r"^(?:SCP|SELARL|SAS|SARL|SCI|SA|Tribunal|Cour|Clinique|Centre|H[oô]pital|CHU|CHR|Mairie|Association|[ÉE]cole|Lyc[ée]e|Coll[èe]ge|Universit[ée]|Cabinet|[ÉE]tude|Soci[ée]t[ée]|Banque|Groupe)\b",re.I)
PREP=re.compile(r"^(?:en|le|du|au|depuis|vers|d[èe]s|fin|d[ée]but|mi|courant|avant|apr[èe]s)\s+(?=\S)",re.I)
VOIE=re.compile(r"\b(?:rue|avenue|av|bd|boulevard|place|route|chemin|impasse|all[ée]es?|quai|cours|square|zone|ZA|ZI|ZAC|parc|b[âa]t|r[ée]sidence|lieu-dit|BP|CS|cedex|passage|faubourg|esplanade|voie|villa|hameau|immeuble|tour|[ée]tage)\b",re.I)
PAYS=set("france allemagne espagne italie belgique suisse luxembourg royaume-uni angleterre écosse irlande portugal pays-bas autriche pologne russie ukraine grèce turquie suède norvège danemark finlande islande hongrie roumanie bulgarie serbie croatie canada états-unis usa mexique brésil argentine chili chine japon inde vietnam australie maroc algérie tunisie égypte sénégal mali cameroun congo burkina-faso burundi iran irak israël syrie liban europe afrique asie amérique québec bretagne normandie provence alsace lorraine bourgogne corse occitanie paca".split())
def lit(f): return {json.loads(l)["id"]:json.loads(l) for l in open(f)}
nom=sys.argv[1]; S=lit(f"travail/{nom}_silver.jsonl"); A=[lit(f"pred/{m}__s_{nom}.jsonl") for m in ("noirci","eu-pii-anonimization-multilang-v3")]
nb=ig=0
with open(f"travail/{nom}_final.jsonl","w") as o:
    for i,d in S.items():
        t=d["text"]; e=[]; pris=[0]*len(t)
        for x in d["entities"]:
            a,b,y=x["start"],x["end"],x["type"]
            m=CIV.match(t[a:b])
            if m: a+=m.end()
            if y in("DATE","DATE_BIRTH"):
                m=PREP.match(t[a:b]); a+=m.end() if m else 0
            if a>=b: continue
            v=t[a:b]
            if y=="ADDRESS" and not any(c.isdigit() for c in v) and not VOIE.search(v): y="CITY"
            if y in("PERSON","ADDRESS") and ORG.match(v): y="COMPANY"
            if y in("CITY","ADDRESS","COMPANY") and v.lower().replace(" ","-") in PAYS: y="IGNORE"
            if y=="PERSON" and not any(c.isupper() for c in v) and len(v)<4: y="IGNORE"
            e.append({"start":a,"end":b,"type":y}); pris[a:b]=[1]*(b-a); nb+=1
        for p in A:
            for x in p.get(i,{"entities":[]})["entities"]:
                # morceaux libres seulement
                a=None
                for k in range(x["start"],min(x["end"],len(t))+1):
                    libre=k<min(x["end"],len(t)) and not pris[k]
                    if libre and a is None: a=k
                    if not libre and a is not None:
                        u,w=a,k; a=None
                        while u<w and not t[u].isalnum(): u+=1
                        while w>u and not t[w-1].isalnum(): w-=1
                        if w-u>=2: e.append({"start":u,"end":w,"type":"IGNORE"}); pris[u:w]=[1]*(w-u); ig+=1
        # une zone indecise collee a un mot etiquete ne doit pas le couper
        o.write(json.dumps({"id":i,"domain":nom,"text":t,"entities":sorted(e,key=lambda z:z["start"])},ensure_ascii=False)+"\n")
print(nom,len(S),"docs",nb,"etiquettes",ig,"zones indecises")

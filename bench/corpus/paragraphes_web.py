"""Vrais paragraphes francais du web (FineWeb2, ODC-By), choisis pour ressembler a du professionnel."""
import json, random, re, itertools
from datasets import load_dataset
random.seed(5)
PRO=re.compile(r"\b(devis|facture|client|soci[ée]t[ée]|prestataire|contrat|rendez-vous|cordialement|SARL|SAS|dossier|agence|r[ée]union|livraison|commande|directeur|g[ée]rant|associ[ée]|fournisseur|cabinet|contactez|recrut|logiciel|partenaire|fond[ée]e? par)\b",re.I)
MAJ=re.compile(r"(?<=[a-zé,] )[A-Z][\wÀ-ÿ-]{2,}")
d=load_dataset("HuggingFaceFW/fineweb-2",name="fra_Latn",split="train",streaming=True)
out=[]; vus=set()
for r in d.shuffle(seed=7,buffer_size=5000):
    ps=[p.strip() for p in r["text"].split("\n") if p.strip()]
    # morceaux de 300 a 1400 caracteres
    b=[];m=[]
    for p in ps:
        m.append(p)
        if sum(map(len,m))>random.randint(300,1100): b.append("\n".join(m)); m=[]
    random.shuffle(b); k=0
    for t in b:
        if 250<=len(t)<=1500 and len(PRO.findall(t))>=2 and len(MAJ.findall(t))>=3 and t[:80] not in vus:
            vus.add(t[:80]); out.append({"id":f"w{len(out)}","domain":"web","text":t}); k+=1
            if k==2: break
    if len(out)>=9000: break
json.dump(out,open("/w/web.json","w"),ensure_ascii=False); print(len(out),sum(len(x["text"]) for x in out)//len(out))
for x in random.sample(out,3): print("--",x["text"][:300].replace("\n"," / "))

"""annoter.py generer|annoter entree sortie [n]"""
import sys, json, random, re
from vllm import LLM, SamplingParams
from vllm.sampling_params import StructuredOutputsParams
T=["PERSON","COMPANY","ADDRESS","CITY","EMAIL","PHONE","DATE","DATE_BIRTH","IBAN","NIR","SIREN","SIRET","TVA","CARD","PLATE","RG","REF","URL","SECRET","ACCOUNT","AMOUNT","IP","AGE"]
SYS="""Tu annotes des textes français pour un outil qui retire les données identifiantes avant envoi à une IA. Tu relèves TOUTES les mentions, recopiées exactement comme dans le texte (casse, accents, fautes), sans rien corriger.
Types :
- PERSON : nom d'une personne (prénom, nom, initiales, pseudonyme), SANS la civilité (« Mme Durand » donne « Durand »). Aussi les prénoms seuls et les signatures. Pas les fonctions (« le directeur »), pas les personnages historiques servant de nom de rue (cela fait partie de ADDRESS).
- COMPANY : organisation nommée : entreprise, marque, éditeur, association, cabinet, club, école, hôpital, administration, tribunal ou étude (« SCP Foussard et Froger » est une COMPANY, pas une PERSON). Le nom seul, avec sa forme juridique si elle est accolée. Pas les mots génériques (« la société », « notre agence »), pas les noms de produits ou de technologies, pas les diplômes.
- ADDRESS : adresse postale : numéro et voie, code postal, complément, boîte postale. CITY : commune, quartier ou lieu précis cité. JAMAIS un pays, une région ou un département seul. Un tribunal ou une clinique n'est pas une ADDRESS.
- DATE : date complète ou partielle (« 12 mars », « mars 2024 », « lundi 3 juin »), DATE_BIRTH si c'est une naissance. AGE : âge d'une personne. AMOUNT : somme d'argent avec sa devise.
- REF : référence qui désigne un dossier, client, contrat, facture, commande, matricule. ACCOUNT : numéro de compte. SECRET : mot de passe, code, clé, jeton. RG : numéro de rôle d'un tribunal.
- EMAIL, PHONE, URL (y compris les domaines nus), IP, IBAN, NIR, SIREN, SIRET, TVA, CARD, PLATE.
Réponds en JSON : une liste d'objets {"t": type, "v": texte exact}. Parcours le texte du début à la fin, y compris en-têtes, tableaux, signatures et noms en CAPITALES, et n'oublie aucune organisation ni aucun montant. Une valeur citée plusieurs fois sous la même forme n'est donnée qu'une fois ; sous une autre forme (« Dupont », « M. DUPONT »), donne chaque forme. Liste vide si rien."""
SCH={"type":"array","maxItems":80,"items":{"type":"object","properties":{"t":{"enum":T},"v":{"type":"string","maxLength":160}},"required":["t","v"]}}
def main():
    mode,src,dst=sys.argv[1:4]
    llm=LLM("Qwen/Qwen3.6-35B-A3B-FP8",max_model_len=6144,gpu_memory_utilization=0.92,max_num_seqs=192,enable_prefix_caching=True,limit_mm_per_prompt={"image":0,"video":0})
    def chat(ms,sp): return [o.outputs[0].text for o in llm.chat(ms,sp,chat_template_kwargs={"enable_thinking":False},use_tqdm=False)]
    if mode=="generer":
        n=int(sys.argv[4]); rng=random.Random(11); P=json.load(open("/w/depot/data/real_values_pool.json")); ent=[l.strip() for l in open("/w/marques.txt")]
        G=["un courriel interne pressé, avec des abréviations","une réponse à un client mécontent","un fil de trois courriels cités avec leurs en-têtes (De, À, Envoyé, Objet)","un compte rendu de réunion en style télégraphique","un devis en texte brut avec lignes et totaux","une facture copiée depuis un PDF, colonnes mal alignées","un message WhatsApp ou Slack entre collègues, sans majuscules partout","un contrat de prestation (extrait)","une lettre de mise en demeure","une fiche de suivi RH","un ticket de support technique avec identifiants et journaux","un courrier de notaire ou d'huissier","un compte rendu médical ou social","un bulletin de paie recopié","une prise de notes d'appel commercial","un courrier d'agence immobilière","un cahier des charges court","une relance de facture impayée","un curriculum vitae condensé","un procès-verbal d'assemblée"]
        ms=[]
        for i in range(n):
            p=[(rng.choice(P["first_names_insee"]).title()+" "+rng.choice(P["persons"])["last"].title()) for _ in range(rng.randint(1,4))]; c=rng.sample(ent,rng.randint(1,4)); v=rng.sample(P["cities"],2)
            cons=rng.choice(["phrases longues","style sec","quelques fautes de frappe","ton familier","ton très formel","beaucoup de sigles","texte dense sans titres","listes à tirets"])
            ms.append([{"role":"user","content":f"Écris {rng.choice(G)}, en français, réaliste, comme on en trouve vraiment dans une entreprise ({cons}). Secteur : {rng.choice(['bâtiment','comptabilité','juridique','santé','logiciel','transport','restauration','immobilier','industrie','association','formation','assurance','commerce','agence de communication'])}. Cite naturellement, parfois sous une forme abrégée ou seulement le prénom : personnes {', '.join(p)} ; organisations {', '.join(c)} (écrites dans la casse où on les écrit d'habitude, sans les présenter) ; lieux {', '.join(v)}. Ajoute selon le cas dates sous des formes variées, montants, téléphones, courriels, adresses, références de dossier. Entre 80 et 350 mots. Donne seulement le texte."}])
        r=chat(ms,SamplingParams(temperature=1.0,top_p=0.95,max_tokens=900,seed=3))
        docs=[{"id":f"c{i}","domain":"courrier","text":t.strip()} for i,t in enumerate(r) if 150<len(t.strip())<3500]
    else: docs=json.load(open(src)) if src.endswith(".json") else [json.loads(l) for l in open(src)]
    r=chat([[{"role":"system","content":SYS},{"role":"user","content":"Texte :\n<<<\n"+d["text"]+"\n>>>"}] for d in docs],SamplingParams(temperature=0,max_tokens=2200,structured_outputs=StructuredOutputsParams(json=SCH)))
    ko=perdu=0; mot=lambda c:c.isalnum()
    with open(dst,"w") as f:
        for d,x in zip(docs,r):
            try: L=json.loads(x)
            except Exception: ko+=1; continue
            t=d["text"]; pris=[False]*len(t); e=[]
            for o in sorted(L,key=lambda o:-len(o["v"])):
                v=o["v"].strip()
                if len(v)<2: continue
                k=0;tr=False
                while (k:=t.find(v,k))>=0:
                    a,b=k,k+len(v); k=b
                    if (a and mot(t[a-1]) and mot(t[a])) or (b<len(t) and mot(t[b-1]) and mot(t[b])) : continue
                    tr=True
                    if any(pris[a:b]): continue
                    pris[a:b]=[True]*(b-a); e.append({"start":a,"end":b,"type":o["t"],"value":v})
                perdu+=not tr
            f.write(json.dumps({**d,"entities":sorted(e,key=lambda s:s["start"])},ensure_ascii=False)+"\n")
    print(len(docs),"docs, json casse",ko,", valeurs non retrouvees",perdu)

if __name__=='__main__': main()

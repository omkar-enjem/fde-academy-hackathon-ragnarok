"""92 document and everyday questions, asked of a running site with real AI models.
Run: python eval/test_rules_live.py URL/ask answers.json. It uses the free daily allowance of the models, so do not run it just before a demo.
"""
import json,sys,time,urllib.request,re,threading
from concurrent.futures import ThreadPoolExecutor
U=sys.argv[1]
def ask(q,u):
    r=urllib.request.Request(U,data=json.dumps({"question":q,"user":u}).encode(),headers={"Content-Type":"application/json"})
    t=time.time()
    try: j=json.loads(urllib.request.urlopen(r,timeout=60).read())
    except Exception as e: j={"answer":f"ERR {e}","value":None,"sources":[],"refused":None}
    j['s']=round(time.time()-t,1); return j
rows=[json.loads(l) for l in open('eval/rules_all.jsonl')]
def one(r):
    a=ask(r['question'],r['user']); txt=(str(a['value'])+' '+a['answer']).lower().replace(',','')
    ok=any(re.search(x.lower().replace(',',''),txt) for x in r['says'])
    cite=(not r['clause']) or any(f in s and w in s for s in a['sources'] for f,w in r['clause'])
    return r,a,ok,cite
with ThreadPoolExecutor(2) as ex: res=list(ex.map(one,rows))
json.dump([(r,a,o,c) for r,a,o,c in res],open(sys.argv[2],'w'),ensure_ascii=False)
for r,a,o,c in res:
    if not o or not c: print('ANSWER' if not o else 'source',r['id'],r['question'],'=>',a['value'],'|',a['answer'][:200].replace('\n',' '),'|',a['sources'][:3],a['s'])
print(sum(o for _,_,o,_ in res),'of',len(res),'right;',sum(c for *_,c in res),'cited; slowest',max(a['s'] for _,a,*_ in res), 'no model:',sum('model unavailable' in a['answer'] for _,a,*_ in res))

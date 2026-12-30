import json,urllib.request as u
D='@HOME@/Zotero/zocrates-data/'
def call(m,p,b=None,t=600):
    tok=open(D+'backend.auth').read().strip()
    r=u.Request('http://127.0.0.1:@BACKEND_PORT@'+p,None if b is None else json.dumps(b).encode(),{'Authorization':'Bearer '+tok,'Content-Type':'application/json'},method=m)
    with u.urlopen(r,timeout=t) as f: return json.load(f)

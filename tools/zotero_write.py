"""Add papers, PDFs and notes to the live Zotero library through its local API."""
import hashlib, html, json, os, re, shutil, tempfile, time, urllib.error, urllib.parse as up, urllib.request as u
BASE='@HOME@/tools/'; Z='http://127.0.0.1:@ZOTERO_PORT@'; API=Z+'/api/users/0/'; UA={'User-Agent':'paper-library-tool/1.0'}
def _http(url, data=None, headers=None, method=None, t=40):
    with u.urlopen(u.Request(url, data, headers or {}, method=method), timeout=t) as f: return f.status, f.headers, f.read()
def get(p): return json.loads(_http(API+p)[2])
def _wh(ct='application/json', **x):
    sid=_http(Z+'/api/')[1]['Zotero-Server-ID']
    return {'Zotero-API-Key':json.load(open(BASE+'zotero_key.json'))['key'],'Zotero-Server-ID':sid,'Content-Type':ct,**x}
def _create(item):
    r=json.loads(_http(API+'items', json.dumps([item]).encode(), _wh(), 'POST')[2])
    if not r.get('successful'): raise RuntimeError('Zotero refused the item: '+json.dumps(r.get('failed'))[:300])
    return r['successful']['0']['key']
def norm_doi(s): 
    m=re.search(r'10\.\d{4,9}/[^\s"<>]+', up.unquote(s or '')); return m.group(0).rstrip('.,;)').lower() if m else None
def arxiv_id(s):
    m=re.search(r'(?:arxiv[:./ ]|abs/|pdf/)\s*(\d{4}\.\d{4,5})', s or '', re.I) or re.fullmatch(r'\s*(\d{4}\.\d{4,5})(v\d+)?\s*', s or ''); return m.group(1) if m else None
def collections():
    c={x['key']:x['data'] for x in get('collections')}
    def path(k): d=c[k]; return (path(d['parentCollection'])+' / ' if d.get('parentCollection') else '')+d['name']
    return {k:path(k) for k in c}
def find_collection(name):
    if not name: return None
    cs=collections(); n=re.sub(r'\s*/\s*',' / ',name.strip().lower())
    for f in (lambda p:p==n, lambda p:p.split(' / ')[-1]==n, lambda p:n in p):
        hit=[k for k,p in cs.items() if f(p.lower())]
        if len(hit)==1: return hit[0]
        if len(hit)>1: raise ValueError('Several collections match: '+'; '.join(cs[k] for k in hit))
    raise ValueError(f'No collection matches "{name}". Existing: '+'; '.join(sorted(cs.values())))
def create_collection(name, parent=None):
    name=re.sub(r'\s+',' ',name or '').strip()
    if not name: raise ValueError('A collection name is needed')
    par=find_collection(parent)
    for x in get('collections'):
        d=x['data']
        if d['name'].strip().lower()==name.lower() and (d.get('parentCollection') or None)==par: return {'status':'already_exists','collection':collections()[x['key']]}
    r=json.loads(_http(API+'collections',json.dumps([{'name':name,'parentCollection':par or False}]).encode(),_wh(),'POST')[2])
    if not r.get('successful'): raise RuntimeError('Zotero refused the collection: '+json.dumps(r.get('failed'))[:300])
    return {'status':'created','collection':collections()[r['successful']['0']['key']]}
def put_in_collection(item_key, collection, remove_from=None):
    col=find_collection(collection); old=find_collection(remove_from)
    if not col: raise ValueError('A collection name is needed')
    x=get('items/'+item_key)
    if x['data'].get('parentItem'): x=get('items/'+x['data']['parentItem'])
    d=x['data']; have=d.get('collections',[]); new=[c for c in have if c!=old or c==col]+([] if col in have else [col])
    if new!=have: _http(API+'items/'+d['key'],json.dumps({'collections':new}).encode(),_wh(**{'If-Unmodified-Since-Version':str(x['version'])}),'PATCH')
    cs=collections(); return {'status':'updated' if new!=have else 'already_there','title':d.get('title'),'collections':[cs.get(c) for c in new]}
def _patch(kind,key,ver,data): _http(API+f'{kind}/{key}',json.dumps(data).encode(),_wh(**{'If-Unmodified-Since-Version':str(ver)}),'PATCH')
def _log(what):
    """Every edit, trash and restore is written down with the old values, so it can be put back."""
    with open(BASE+'changes.log','a') as f: f.write(json.dumps({'time':time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime()),**what},ensure_ascii=False)+'\n')
def _key(k):
    k=(k or '').strip()
    if not re.fullmatch('[A-Z0-9]{8}',k): raise ValueError('That is not a Zotero item key')
    return k
def _under(k,cs):
    out=[k]
    for x in cs.values():
        if x['data'].get('parentCollection')==k: out+=_under(x['key'],cs)
    return out
def edit_collection(collection, new_name=None, new_parent=None, to_top_level=False):
    k=find_collection(collection)
    if not k: raise ValueError('A collection name is needed')
    cs={x['key']:x for x in get('collections')}; x=cs[k]; old=collections()[k]; ch={}
    if new_name is not None:
        n=re.sub(r'\s+',' ',new_name).strip()
        if not n: raise ValueError('The new name is empty')
        if n!=x['data']['name']: ch['name']=n
    if new_parent and to_top_level: raise ValueError('Give either new_parent or to_top_level, not both')
    par=False if to_top_level else find_collection(new_parent) if new_parent else x['data'].get('parentCollection') or False
    if par in _under(k,cs): raise ValueError('A collection cannot go inside itself')
    if par!=(x['data'].get('parentCollection') or False): ch['parentCollection']=par
    if not ch: return {'status':'nothing_to_change','collection':old}
    nm=ch.get('name',x['data']['name']).lower()
    if any(y['key']!=k and y['data']['name'].strip().lower()==nm and (y['data'].get('parentCollection') or False)==par for y in cs.values()): raise ValueError('There is already a collection with that name there')
    _log({'action':'edit_collection','key':k,'before':{f:x['data'].get(f) for f in ch},'after':ch})
    _patch('collections',k,x['version'],ch); return {'status':'updated','before':old,'collection':collections()[k]}
def remove_from_collection(item_key, collection):
    col=find_collection(collection); x=get('items/'+_key(item_key))
    if x['data'].get('parentItem'): x=get('items/'+x['data']['parentItem'])
    d=x['data']; have=d.get('collections',[]); cs=collections()
    if not col or col not in have: raise ValueError('That paper is not in that collection')
    new=[c for c in have if c!=col]; _log({'action':'remove_from_collection','key':d['key'],'title':d.get('title'),'before':{'collections':have}})
    _patch('items',d['key'],x['version'],{'collections':new})
    return {'status':'removed_from_collection','title':d.get('title'),'still_in':[cs.get(c) for c in new] or 'no collection, but still in My Library'}
_FIXED={'key','version','itemType','parentItem','collections','relations','dateAdded','dateModified','deleted','tags','creators','linkMode','filename','md5','mtime','contentType','charset','note','path','inPublications'}
def _authors(names):
    cr=[]
    for a in names:
        a=a.strip()
        if ',' in a: l,f=a.split(',',1); cr.append({'creatorType':'author','firstName':f.strip(),'lastName':l.strip()})
        elif a: cr.append({'creatorType':'author','name':a})
    return cr
def edit_paper(item_key, fields=None, authors=None, add_tags=None, remove_tags=None):
    x=get('items/'+_key(item_key)); d=x['data']; ch={}
    if d['itemType'] in('attachment','note','annotation'): raise ValueError('Give the key of the paper, not of a PDF or note. For a note use edit_note.')
    for f,v in (fields or {}).items():
        if f in _FIXED or f not in d: raise ValueError(f'"{f}" cannot be edited here. Fields of this paper: '+', '.join(sorted(k for k in d if k not in _FIXED)))
        if str(v)!=str(d[f]): ch[f]=str(v)
    if 'title' in ch and not ch['title'].strip(): raise ValueError('The title cannot be empty')
    if authors is not None:
        cr=_authors(authors)
        if not cr: raise ValueError('The author list is empty')
        cr+=[c for c in d.get('creators',[]) if c.get('creatorType')!='author']
        if cr!=d.get('creators'): ch['creators']=cr
    if add_tags or remove_tags:
        rm={t.lower() for t in remove_tags or []}; tg=[t for t in d.get('tags',[]) if t['tag'].lower() not in rm]; have={t['tag'].lower() for t in tg}
        tg+=[{'tag':t.strip()} for t in dict.fromkeys(add_tags or []) if t.strip() and t.strip().lower() not in have]
        if tg!=d.get('tags',[]): ch['tags']=tg
    if not ch: return {'status':'nothing_to_change','title':d.get('title')}
    old={f:d.get(f) for f in ch}; _log({'action':'edit_paper','key':d['key'],'title':d.get('title'),'before':old,'after':ch})
    _patch('items',d['key'],x['version'],ch); return {'status':'updated','title':ch.get('title',d.get('title')),'before':old,'after':{f:get('items/'+d['key'])['data'].get(f) for f in ch}}
def list_notes(item_key):
    k=_key(item_key); d=get('items/'+k)['data']; k=d.get('parentItem') or k
    return [{'note_key':c['key'],'text':re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',c['data'].get('note',''))))[:300].strip()} for c in get(f'items/{k}/children') if c['data']['itemType']=='note']
def edit_note(note_key, markdown):
    x=get('items/'+_key(note_key)); d=x['data']
    if d['itemType']!='note': raise ValueError('That is not a note')
    if not (markdown or '').strip(): raise ValueError('The new text is empty. To delete the note, use move_to_trash.')
    if 'data-attachment-key' in d['note'] or 'data-citation' in d['note'] or 'data-annotation' in d['note']: raise ValueError('This note holds pictures, citations or highlights that a rewrite would lose. Edit it in Zotero, or add a new note.')
    _log({'action':'edit_note','key':d['key'],'before':{'note':d['note']}}); _patch('items',d['key'],x['version'],{'note':md_html(markdown)}); return {'status':'updated','note_key':d['key']}
def trash_item(item_key):
    x=get('items/'+_key(item_key)); d=x['data']
    if d['itemType']=='annotation': raise ValueError('Highlights are deleted in Zotero itself')
    if d.get('deleted'): return {'status':'already_in_trash','title':d.get('title')}
    n=[c['data'] for c in get(f"items/{d['key']}/children")] if d['itemType'] not in('note','attachment') else []
    _log({'action':'trash_item','key':d['key'],'type':d['itemType'],'title':d.get('title')}); _patch('items',d['key'],x['version'],{'deleted':1})
    return {'status':'moved_to_trash','item_key':d['key'],'type':d['itemType'],'title':d.get('title') or re.sub('<[^>]+>',' ',d.get('note',''))[:80].strip(),'also_in_trash_with_it':f"{sum(c['itemType']=='attachment' for c in n)} files and {sum(c['itemType']=='note' for c in n)} notes",'undo':'restore_from_trash'}
def trash_collection(collection):
    k=find_collection(collection)
    if not k: raise ValueError('A collection name is needed')
    cs={x['key']:x for x in get('collections')}; names=collections(); ks=_under(k,cs)
    n=len({i['key'] for c in ks for i in get(f'collections/{c}/items/top')})
    _log({'action':'trash_collection','keys':ks,'names':[names[c] for c in ks]})
    for c in reversed(ks): x=get('collections/'+c); _patch('collections',c,x['version'],{'deleted':True})
    return {'status':'moved_to_trash','collection':names[k],'subcollections_with_it':[names[c] for c in ks[1:]],'papers_kept_in_library':n,'undo':'restore_from_trash'}
def _trashed_cols():
    """Trashed collections this tool put there and that are still in the trash, newest first."""
    out=[]
    try: L=[json.loads(l) for l in open(BASE+'changes.log')]
    except FileNotFoundError: return out
    seen=set()
    for l in reversed(L):
        if l['action']!='trash_collection' or l['keys'][0] in seen: continue
        try: d=get('collections/'+l['keys'][0])['data']
        except urllib.error.HTTPError: continue
        if d.get('deleted'): out.append(l); seen.update(l['keys'])
    return out
def list_trash():
    return {'items':[{'item_key':i['key'],'type':i['data']['itemType'],'title':i['data'].get('title') or re.sub('<[^>]+>',' ',i['data'].get('note',''))[:80].strip()} for i in get('items/trash') if i['data'].get('deleted')],
            'collections':[{'key':l['keys'][0],'name':l['names'][0],'when':l['time']} for l in _trashed_cols()],'note':'Only collections put in the Trash from this chat are listed. Zotero shows the rest, and only Zotero can empty the Trash.'}
def restore_from_trash(key):
    k=_key(key)
    for l in _trashed_cols():
        if l['keys'][0]==k:
            _log({'action':'restore_collection','keys':l['keys']})
            for c in l['keys']: x=get('collections/'+c); _patch('collections',c,x['version'],{'deleted':False})
            return {'status':'restored','collection':collections()[k]}
    x=get('items/'+k); d=x['data']
    if not d.get('deleted'): return {'status':'not_in_trash','title':d.get('title')}
    _log({'action':'restore_item','key':k}); _patch('items',k,x['version'],{'deleted':0}); return {'status':'restored','title':d.get('title')}
def _t(s): return re.sub(r'\W+',' ',re.sub('<[^>]+>','',s or '')).strip().lower()
def find_existing(doi=None, title=None, arxiv=None):
    for i in get('items'):
        d=i['data']
        if d['itemType'] in('attachment','note','annotation'): continue
        if doi and (norm_doi(d.get('DOI')) or norm_doi(d.get('extra')) or norm_doi(d.get('url')))==doi: return d
        if arxiv and arxiv in (d.get('url','')+d.get('extra','')+d.get('archiveID','')+d.get('DOI','')): return d
        if title and _t(title) and _t(d.get('title'))==_t(title): return d
def lookup(doi):
    d=json.loads(_http('https://doi.org/'+up.quote(doi),headers={**UA,'Accept':'application/vnd.citationstyles.csl+json'})[2])
    one=lambda v:(v[0] if v else '') if isinstance(v,list) else (v or '')
    typ={'article-journal':'journalArticle','journal-article':'journalArticle','paper-conference':'conferencePaper','proceedings-article':'conferencePaper','chapter':'bookSection','book-chapter':'bookSection','book':'book','monograph':'book','thesis':'thesis','dissertation':'thesis','report':'report','dataset':'dataset','posted-content':'preprint','article':'preprint'}.get(d.get('type'),'journalArticle')
    if '48550/arxiv' in doi: typ='preprint'
    dp=((d.get('issued') or d.get('published') or {}).get('date-parts') or [[]])[0]
    it={'itemType':typ,'title':html.unescape(re.sub('<[^>]+>','',one(d.get('title')))),'DOI':doi,'url':'https://doi.org/'+doi,'date':'-'.join(f'{x:02d}' if n else str(x) for n,x in enumerate(int(y) for y in dp if y)),
        'abstractNote':html.unescape(re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',d.get('abstract') or ''))).strip(),
        'creators':[({'creatorType':'author','firstName':a.get('given',''),'lastName':a['family']} if a.get('family') else {'creatorType':'author','name':a.get('literal') or a.get('name') or ''}) for a in d.get('author',[])]}
    ct=html.unescape(one(d.get('container-title')))
    if typ=='journalArticle': it.update(publicationTitle=ct,volume=str(d.get('volume','')),issue=str(d.get('issue','')),pages=str(d.get('page','')),ISSN=one(d.get('ISSN')))
    elif typ=='conferencePaper': it.update(proceedingsTitle=ct,pages=str(d.get('page','')),publisher=d.get('publisher',''))
    elif typ=='bookSection': it.update(bookTitle=ct,pages=str(d.get('page','')),publisher=d.get('publisher',''))
    elif typ=='preprint': it.update(repository='arXiv' if 'arxiv' in doi else d.get('publisher',''))
    elif typ in('book','report'): it['publisher' if typ=='book' else 'institution']=d.get('publisher','')
    if not it['title']: raise ValueError('The DOI record has no title')
    return it
def pdf_urls(doi, ax):
    out=[f'https://arxiv.org/pdf/{ax}'] if ax else []
    if doi:
        try:
            w=json.loads(_http('https://api.openalex.org/works/doi:'+up.quote(doi),headers=UA,t=20)[2])
            for l in [w.get('best_oa_location')]+(w.get('locations') or []):
                if l and l.get('is_oa') and l.get('pdf_url') and l['pdf_url'] not in out: out.append(l['pdf_url'])
        except Exception: pass
    return out[:4]
def fetch_pdf(urls):
    for x in urls:
        if not x.startswith('https://') and not x.startswith('http://'): continue
        try:
            with u.urlopen(u.Request(x,headers={**UA,'Accept':'application/pdf'}),timeout=40) as f: b=f.read(100_000_001)
            if b[:1024].find(b'%PDF')>=0 and len(b)<=100_000_000:
                p=os.path.join(tempfile.mkdtemp(prefix='pdf-'),'paper.pdf'); open(p,'wb').write(b); return p,x
        except Exception: continue
    return None,None
def _name(d):
    c=[x.get('lastName') or x.get('name') or '' for x in d.get('creators',[])] ; y=re.search(r'\d{4}',d.get('date',''))
    n=' - '.join(x for x in ((c[0]+(' et al.' if len(c)>2 else ' and '+c[1] if len(c)==2 else '')) if c else '', y.group(0) if y else '', d.get('title','')) if x)
    return re.sub(r'\s+',' ',re.sub(r'[<>:"/\\|?*\x00-\x1f]','',n))[:140].strip(' .')+'.pdf'
def attach_pdf(item_key, path, remove_tag=True):
    path=os.path.realpath(os.path.expanduser(path))
    with open(path,'rb') as f: b=f.read()
    if b[:1024].find(b'%PDF')<0: raise ValueError('That file is not a PDF')
    par=get('items/'+item_key)['data']
    if par['itemType'] in('attachment','note'): raise ValueError('Give the key of the paper, not of a PDF or note')
    md5=hashlib.md5(b).hexdigest()
    for c in get(f'items/{item_key}/children'):
        if c['data'].get('md5')==md5: return {'status':'already_attached','attachment_key':c['key']}
    fn=_name(par); k=_create({'itemType':'attachment','linkMode':'imported_file','parentItem':item_key,'title':'Full Text PDF','contentType':'application/pdf','filename':fn,'tags':[]})
    F='application/x-www-form-urlencoded'; hd={'If-None-Match':'*'}
    r=json.loads(_http(API+f'items/{k}/file',up.urlencode({'md5':md5,'filename':fn,'filesize':len(b),'mtime':int(time.time()*1000)}).encode(),_wh(F,**hd),'POST')[2])
    if not r.get('exists'):
        _http(r['url'],r.get('prefix','').encode()+b+r.get('suffix','').encode(),_wh(r.get('contentType') or 'application/pdf'),'POST',t=120)
        _http(API+f'items/{k}/file',up.urlencode({'upload':r['uploadKey']}).encode(),_wh(F,**hd),'POST')
    if remove_tag and any(t['tag']=='needs-pdf' for t in par.get('tags',[])):
        cur=get('items/'+item_key); _http(API+'items/'+item_key,json.dumps({'tags':[t for t in cur['data']['tags'] if t['tag']!='needs-pdf']}).encode(),_wh(**{'If-Unmodified-Since-Version':str(cur['version'])}),'PATCH')
    return {'status':'attached','attachment_key':k,'filename':fn}
def add_paper(identifier, collection=None, pdf_path=None):
    ax=arxiv_id(identifier); doi=norm_doi(identifier) or (f'10.48550/arxiv.{ax}' if ax else None)
    if not doi: raise ValueError('Give a DOI, a doi.org link, or an arXiv ID/link. For a title, find its DOI with discover_papers_online first.')
    if not ax and '48550/arxiv.' in doi: ax=doi.split('arxiv.')[1]
    col=find_collection(collection); it=lookup(doi); old=find_existing(doi,it['title'],ax)
    if old:
        r={'status':'already_in_library','item_key':old['key'],'title':old['title'],'collections':[collections().get(c) for c in old.get('collections',[])]}
        if pdf_path: r['pdf']=attach_pdf(old['key'],pdf_path)
        return r
    src=None; p=pdf_path
    if not p: p,src=fetch_pdf(pdf_urls(doi,ax))
    it.update(collections=[col] if col else [],tags=[] if p else [{'tag':'needs-pdf'}]); key=_create(it)
    r={'status':'added','item_key':key,'title':it['title'],'collection':collections().get(col) if col else None,'doi':doi}
    if p: r['pdf']=attach_pdf(key,p); r['pdf_source']=src or 'file you gave'
    else: r['pdf']='none found (tagged needs-pdf)'; r['get_it_here']='https://doi.org/'+doi
    if src: shutil.rmtree(os.path.dirname(p),ignore_errors=True)
    return r
def add_paper_manual(title, authors, year='', item_type='journalArticle', publication='', url='', collection=None, pdf_path=None):
    F={'journalArticle':'publicationTitle','conferencePaper':'proceedingsTitle','bookSection':'bookTitle','book':'publisher','thesis':'university','report':'institution','preprint':'repository','document':'publisher'}
    if item_type not in F: raise ValueError('item_type must be one of: '+', '.join(F))
    if not (title or '').strip(): raise ValueError('A title is needed')
    if pdf_path:
        with open(os.path.realpath(os.path.expanduser(pdf_path)),'rb') as f:
            if f.read(1024).find(b'%PDF')<0: raise ValueError('That file is not a PDF')
    col=find_collection(collection); old=find_existing(title=title)
    if old:
        r={'status':'already_in_library','item_key':old['key'],'title':old['title']}
        if pdf_path: r['pdf']=attach_pdf(old['key'],pdf_path)
        return r
    cr=[]
    for a in authors or []:
        a=a.strip()
        if ',' in a: l,f=a.split(',',1); cr.append({'creatorType':'author','firstName':f.strip(),'lastName':l.strip()})
        elif a: cr.append({'creatorType':'author','name':a})
    key=_create({'itemType':item_type,'title':title.strip(),'creators':cr,'date':str(year or ''),F[item_type]:publication or '','url':url or '','collections':[col] if col else [],'tags':[] if pdf_path else [{'tag':'needs-pdf'}]})
    r={'status':'added','item_key':key,'title':title,'collection':collections().get(col) if col else None}
    if pdf_path: r['pdf']=attach_pdf(key,pdf_path)
    return r
def _inline(s):
    s=html.escape(s,quote=False); s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s); s=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',s); s=re.sub(r'(?<!\*)\*([^*\s][^*]*)\*',r'<em>\1</em>',s)
    return re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)',lambda m:f'<a href="{m[2].replace(chr(34),"%22")}">{m[1]}</a>',s)
def md_html(t):
    o=[];l=None
    for x in t.strip().splitlines():
        m=re.match(r'\s*([-*]|\d+\.)\s+(.*)',x); k=('ul' if m[1] in '-*' else 'ol') if m else None
        if l and k!=l: o.append(f'</{l}>'); l=None
        if m:
            if not l: o.append(f'<{k}>'); l=k
            o.append(f'<li>{_inline(m[2])}</li>')
        elif h:=re.match(r'(#{1,6})\s+(.*)',x): o.append(f'<h{len(h[1])}>{_inline(h[2])}</h{len(h[1])}>')
        elif x.strip(): o.append(f'<p>{_inline(x)}</p>')
    if l: o.append(f'</{l}>')
    return '\n'.join(o)
def add_note(item_key, markdown):
    if get('items/'+item_key)['data']['itemType'] in('attachment','note'): raise ValueError('Give the key of the paper, not of a PDF or note')
    return {'status':'note_added','note_key':_create({'itemType':'note','parentItem':item_key,'note':md_html(markdown),'tags':[]})}
def drive_status(item_key=None):
    """What the last completed Google Drive update contained, compared with Zotero now."""
    j=lambda f: json.load(open(BASE+f))
    try: man,ids,done=j('manifest.json'),j('drive_ids.json'),j('state.json')
    except FileNotFoundError: return {'status':'no Google Drive update has finished yet'}
    mins=int((time.time()-os.path.getmtime(BASE+'drive_ids.json'))/60); L=lambda i,k: f'https://drive.google.com/{"file/d/"+i+"/view" if k else "drive/folders/"+i}'
    it={i['key']:i['data'] for i in get('items')}; kids={}
    for d in it.values(): kids.setdefault(d.get('parentItem'),[]).append(d)
    up_=lambda k: bool(man.get(k)) and all(p in ids for p in man[k])
    def one(d):
        parts=[c for c in kids.get(d['key'],[]) if c['itemType']=='note' or (c['itemType']=='attachment' and c.get('linkMode','').startswith('imported'))]
        wait=[(c.get('filename') or 'a note') for c in parts if not up_(c['key'])]
        r={'title':d.get('title') or d.get('filename') or '(note)','in_google_drive':up_(d['key']) and not wait,'waiting_for_upload':wait or ([] if up_(d['key']) else ['the whole paper'])}
        if up_(d['key']): r['drive_folders']=[{'folder':p,'link':L(ids[p],os.path.splitext(p)[1]=='.pdf')} for p in man[d['key']]]
        pdf=[c for c in [d]+parts if c.get('contentType')=='application/pdf']; r['has_pdf']=bool(pdf)
        if pdf: r['searchable_in_chat']=any(c['key'] in done.get('done',{}) for c in pdf)
        return r
    note=f'Based on the last upload that changed something, {mins} minutes ago. New papers and edits normally go up within about 5 to 10 minutes, longer while other papers convert.'
    if item_key:
        d=it.get(item_key)
        if not d: raise ValueError('That item is not in the library')
        return {**one(it.get(d.get('parentItem'),d)),'note':note}
    all_=[one(d) for d in it.values() if not d.get('parentItem') and d['itemType']!='annotation']
    return {'papers_total':len(all_),'papers_in_google_drive':sum(x['in_google_drive'] for x in all_),'not_uploaded_yet':[{'title':x['title'],'waiting_for_upload':x['waiting_for_upload']} for x in all_ if not x['in_google_drive']][:40],'note':note}
def missing_pdf():
    it=[i['data'] for i in get('items')]; have={d.get('parentItem') for d in it if d.get('contentType')=='application/pdf'}
    return [{'item_key':d['key'],'title':d.get('title'),'date':d.get('date'),'doi':d.get('DOI'),'link':('https://doi.org/'+d['DOI']) if d.get('DOI') else d.get('url')} for d in it if d['itemType'] not in('attachment','note','annotation') and d['key'] not in have]

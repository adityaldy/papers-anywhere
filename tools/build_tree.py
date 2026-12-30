#!/usr/bin/env python3
"""Build a readable copy of the Zotero library: collection/paper/{PDFs, notes}.
Reads Zotero's local API; only ever writes inside MIRROR. PDFs are hard links (no extra space)."""
import html, json, os, re, shutil, sys, urllib.request
from html.parser import HTMLParser
API = 'http://127.0.0.1:@ZOTERO_PORT@/api/users/0/'
STORE = '@HOME@/Zotero/storage/'
BASE = '@HOME@/tools/'
MIRROR = BASE + 'mirror'

def get(p): return json.load(urllib.request.urlopen(API + p, timeout=60))

def clean(s, n=90):
    s = re.sub(r'<[^>]+>', '', html.unescape(s or ''))
    s = re.sub(r'\s*[:/\\|]\s*', ' - ', s)
    s = re.sub(r'[<>"?*\x00-\x1f]', '', s)
    s = re.sub(r'\s+', ' ', s).strip(' .-')
    if len(s) > n: s = s[:n].rsplit(' ', 1)[0].rstrip(' ,.-') + '…'
    return s or 'Untitled'

class MD(HTMLParser):
    """Small HTML -> Markdown converter for Zotero notes."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.o=[]; self.lists=[]; self.href=[]; self.pre=False; self.row=None; self.rows=[]
    def w(self, s): (self.row[-1] if self.row else self.o).append(s)
    def handle_starttag(self, t, a):
        a = dict(a)
        if re.fullmatch('h[1-6]', t): self.w('\n\n' + '#'*int(t[1]) + ' ')
        elif t in ('p','div','blockquote'):
            if not self.lists and self.row is None: self.w('\n\n' + ('> ' if t=='blockquote' else ''))
        elif t in ('ul','ol'): self.lists.append([t,0]); self.w('' if len(self.lists)>1 else '\n')
        elif t == 'li':
            l = self.lists[-1] if self.lists else ['ul',0]; l[1]+=1
            self.w('\n' + '    '*(max(len(self.lists),1)-1) + (f'{l[1]}. ' if l[0]=='ol' else '- '))
        elif t in ('strong','b'): self.w('**')
        elif t in ('em','i'): self.w('*')
        elif t == 'pre': self.pre=True; self.w('\n\n```\n')
        elif t == 'code' and not self.pre: self.w('`')
        elif t == 'br': self.w('<br>' if self.row is not None else '  \n')
        elif t == 'hr': self.w('\n\n---\n\n')
        elif t == 'a': self.href.append(a.get('href','')); self.w('[')
        elif t == 'table': self.rows=[]
        elif t == 'tr': self.row=[]
        elif t in ('td','th') and self.row is not None: self.row.append([])
    def handle_endtag(self, t):
        if t in ('ul','ol') and self.lists: self.lists.pop(); self.w('' if self.lists else '\n')
        elif t in ('strong','b'): self.w('**')
        elif t in ('em','i'): self.w('*')
        elif t == 'pre': self.pre=False; self.w('\n```\n')
        elif t == 'code' and not self.pre: self.w('`')
        elif t == 'a' and self.href: self.w(f']({self.href.pop()})')
        elif t == 'tr' and self.row is not None: self.rows.append([''.join(c).strip().replace('|','\\|') for c in self.row]); self.row=None
        elif t == 'table' and self.rows:
            n=max(map(len,self.rows)); r=[x+['']*(n-len(x)) for x in self.rows]
            self.o.append('\n\n' + '\n'.join('| '+' | '.join(x)+' |' for x in [r[0],['---']*n]+r[1:]) + '\n\n')
    def handle_data(self, d):
        if not self.pre:
            d = re.sub(r'\s+', ' ', d)
            if d == ' ' and (not self.row) and (not self.o or self.o[-1].endswith('\n')): return
        if self.row is None or self.row: self.w(d)

def to_md(h):
    p = MD(); p.feed(h); p.close()
    return re.sub(r'\n{3,}', '\n\n', ''.join(p.o)).strip() + '\n'

def folder_name(d):
    c = [x.get('lastName') or x.get('name') or '' for x in d.get('creators', []) if x.get('creatorType') in ('author','editor')] or ['']
    who = c[0] + (f' & {c[1]}' if len(c)==2 else ' et al.' if len(c)>2 else '')
    y = re.search(r'\b(1[89]|20)\d\d\b', d.get('date',''))
    head = ' '.join(x for x in (clean(who,40) if who else '', y.group(0) if y else '') if x)
    return (head + ' - ' if head else '') + clean(d.get('title'))

def uniq(used, name, ext=''):
    n, i = name + ext, 2
    while n.lower() in used: n = f'{name} ({i}){ext}'; i += 1
    used.add(n.lower()); return n

def main(only=None):
    items = {i['key']: i['data'] for i in get('items')}
    cols = {c['key']: c['data'] for c in get('collections')}
    if not items: sys.exit('Zotero returned an empty library; nothing changed.')
    kids = {}
    for d in items.values(): kids.setdefault(d.get('parentItem'), []).append(d)
    used, cpath = {}, {}
    def cp(k):
        if k not in cpath:
            par = cols[k].get('parentCollection'); base = cp(par) if par else ''
            cpath[k] = os.path.join(base, uniq(used.setdefault(base, set()), clean(cols[k]['name'], 100)))
        return cpath[k]
    for k in sorted(cols, key=lambda k: (cols[k]['name'], k)): cp(k)
    tmp = MIRROR + '.new'; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    if not only:
        for p in cpath.values(): os.makedirs(os.path.join(tmp, p), exist_ok=True)
    man, st = {}, dict(folders=0, pdf=0, notes=0, html=0, no_pdf=0, missing_files=0)
    tops = sorted((d for d in items.values() if not d.get('parentItem') and d['itemType'] != 'annotation'), key=lambda d: d['key'])
    for d in tops:
        places = [cpath[c] for c in d.get('collections', []) if c in cpath] or ['_Not in a collection']
        for place in places:
            if only and place != only: continue
            name = uniq(used.setdefault(place, set()), folder_name(d)); rel = os.path.join(place, name)
            out = os.path.join(tmp, rel); os.makedirs(out); st['folders'] += 1
            man.setdefault(d['key'], []).append(rel)
            here, has = set(), False
            ch = [d] if d['itemType'] in ('attachment','note') else sorted(kids.get(d['key'], []), key=lambda c: (c.get('dateAdded',''), c['key']))
            for c in ch:
                if c['itemType'] == 'attachment' and c.get('linkMode','').startswith('imported'):
                    fn = c.get('filename') or ''; src = os.path.join(STORE, c['key'], os.path.basename(fn)); ext = os.path.splitext(fn)[1].lower()
                    if not fn or not os.path.isfile(src): st['missing_files'] += 1; continue
                    f = uniq(here, name if ext == '.pdf' else 'Web page', ext); os.link(src, os.path.join(out, f))
                    if ext == '.pdf': has = True; st['pdf'] += 1
                    else: st['html'] += 1
                    man.setdefault(c['key'], []).append(os.path.join(rel, f))
                elif c['itemType'] == 'note':
                    md = to_md(c.get('note','')); line = next((re.sub(r'[#*`>\[\]]', '', l).strip() for l in md.splitlines() if re.search(r'\w', l)), '')
                    f = uniq(here, 'Note - ' + clean(line, 60), '.md'); p = os.path.join(out, f)
                    open(p, 'w', encoding='utf-8').write(md); st['notes'] += 1
                    man.setdefault(c['key'], []).append(os.path.join(rel, f))
            if not has and d['itemType'] not in ('attachment','note'):
                st['no_pdf'] += 1; doi = d.get('DOI',''); url = d.get('url','')
                txt = f"# {clean(d.get('title'), 300)}\n\nZotero has no PDF for this paper yet.\n\n" + (f'- DOI: https://doi.org/{doi}\n' if doi else '') + (f'- Link: {url}\n' if url else '')
                open(os.path.join(out, 'No PDF yet.md'), 'w', encoding='utf-8').write(txt)
    if not st['folders']: sys.exit('Nothing matched; nothing changed.')
    # keep old timestamps for unchanged notes so they are not uploaded again
    for r, _, fs in os.walk(tmp):
        for f in fs:
            if f.endswith('.md'):
                n = os.path.join(r, f); o = os.path.join(MIRROR, os.path.relpath(n, tmp))
                if os.path.isfile(o) and open(o,'rb').read() == open(n,'rb').read(): s = os.stat(o); os.utime(n, ns=(s.st_atime_ns, s.st_mtime_ns))
    shutil.rmtree(MIRROR, ignore_errors=True); os.rename(tmp, MIRROR)
    json.dump(man, open(BASE + 'manifest.json', 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(st))

if __name__ == '__main__': main(sys.argv[1] if len(sys.argv) > 1 else None)

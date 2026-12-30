#!/usr/bin/env python3
"""Describe figures with the FREE Gemini key so search can find them. Runs hourly; stops at the free daily limit and goes on later.
Usage: describe_figures.py [max documents]. Undo: remove the <synthetic_caption> blocks and index again."""
import base64, fcntl, io, json, os, re, sys, time, urllib.error, urllib.request as u
from pathlib import Path
H = os.path.expanduser('~/'); os.chdir(H + 'tools'); os.umask(0o077)
from zoc import call, D
os.environ['ENABLE_VLM_CAPTIONING'] = 'true'
from zocrates.rag import vlm_captioner as V
lock = open('.figures.lock', 'w')
try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError: sys.exit(0)
KEY = open(H + 'run/gemini.env').read().strip().split('=', 1)[1]
MODELS = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite']; GAP = 4.5; CORPUS = Path(D) / 'corpus'
try: st = json.load(open('figures.json'))
except (OSError, ValueError): st = {}
st.setdefault('skip', {}); st.setdefault('docs', {}); st.setdefault('reindex', [])
log = lambda *a: print(*a, flush=True)
def save(): json.dump(st, open('figures.json.tmp', 'w')); os.replace('figures.json.tmp', 'figures.json')
class Limit(Exception): pass
last = [0.0]; strikes = {}
def ask(cap, path):
    """-> (text or None if decorative, model). Raises Limit when every free model is used up."""
    mime, b64 = cap._encode_and_downscale_image(path)
    body = json.dumps({'system_instruction': {'parts': [{'text': V.FIGURE_CAPTION_SYSTEM_PROMPT}]}, 'generationConfig': {'temperature': 0.1, 'maxOutputTokens': 1500},
        'contents': [{'role': 'user', 'parts': [{'text': 'Describe this figure following the system guidelines.'}, {'inline_data': {'mime_type': mime, 'data': b64}}]}]}).encode()
    while MODELS:
        m = MODELS[0]; time.sleep(max(0, last[0] + GAP - time.time())); last[0] = time.time()
        try:
            r = json.load(u.urlopen(u.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', body, {'x-goog-api-key': KEY, 'Content-Type': 'application/json'}), timeout=60))
            t = ''.join(p.get('text', '') for p in ((r.get('candidates') or [{}])[0].get('content') or {}).get('parts', []) if not p.get('thought')).strip()
            strikes.clear()
            if not t: raise ValueError('empty answer')
            return (None if '[DECORATIVE]' in t.upper() else re.sub(r'</?(synthetic_caption|figure|figcaption)[^>]*>', '', t)), m
        except urllib.error.HTTPError as e:
            x = e.read().decode(errors='replace'); strikes[m] = strikes.get(m, 0) + 1
            if e.code not in (429, 500, 503): raise ValueError(f'HTTP {e.code} {x[:150]}')
            if 'PerDay' in x or strikes[m] >= 4: log(m, 'stopped:', e.code, re.findall(r'"quota(?:Id|Value)": "([^"]+)"', x)); MODELS.pop(0)
            else: time.sleep(30)
    raise Limit
V.VLMCaptioner._caption_with_openrouter = lambda self, *a, **k: (None, 'none')   # only descriptions saved below are used; nothing else is contacted
def contents(b):
    """Rebuild the paper's contents list: descriptions shift the line numbers it uses to find sections and figures."""
    from zocrates.rag.toc_generator import generate_toc
    o = json.loads((b / 'toc.json').read_text(encoding='utf-8'))
    return generate_toc((b / 'document.md').read_text(encoding='utf-8'), title=o.get('title'), abstract=o.get('abstract'), abstract_source=o.get('abstract_source') or 'extractive', item_key=o.get('item_key') or b.name, parent_item_key=o.get('parent_item_key'))
cap = V.VLMCaptioner(zotero_data_dir=Path(D).parent); cap.max_images_per_doc = 60
n = 0; limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10**6; out = False
for doc in sorted(CORPUS.glob('*/document.md'), key=lambda p: -p.stat().st_mtime):
    b = doc.parent; k = b.name; stamp = doc.stat().st_mtime
    if st['docs'].get(k) == stamp and k not in st['reindex']: continue
    if n >= limit or out: break
    text = doc.read_text(encoding='utf-8', errors='replace'); refs = [r.split()[0] for r in re.findall(r'!\[.*?\]\((.+?)\)', text)]
    pics = cap.filter_and_select_images(b, refs)
    if pics:
        side = cap.load_sidecar_captions(b); caps = side['captions']; new = errors = 0
        for rel, path in pics:
            sha = V.file_sha256(path)
            if (caps.get(rel) or {}).get('sha256') == sha or sha in st['skip']: continue
            try: t, m = ask(cap, path)
            except Limit: out = True; break
            except Exception as e: errors += 1; log(k, path.name, 'failed:', str(e)[:200]); continue
            if t is None: st['skip'][sha] = 'decorative'; save(); continue
            caps[rel] = {'caption': t, 'provider': 'gemini', 'model': m, 'sha256': sha, 'source': 'vlm_remote'}; new += 1; side['updated_at'] = time.time(); cap.save_sidecar_captions(b, side)
        if new and k not in st['reindex']: st['reindex'].append(k); save()   # remembered, in case this is interrupted before search is updated
        if caps: V.enrich_document_bundle(b, Path(D).parent)
        if k in st['reindex']:
            if (b / 'toc.json').exists():
                from zocrates.rag.toc_generator import save_toc_files
                save_toc_files(b, *contents(b))
            turn = open('/var/lib/paper-library/convert.lock'); fcntl.flock(turn, fcntl.LOCK_EX)
            tok = open(D + 'backend.auth').read().strip(); base = re.search(r"http://127\.0\.0\.1:\d+", open('zoc.py').read())[0]
            r = u.urlopen(u.Request(base + '/batch-index', json.dumps({'keys': [k]}).encode(), {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'}), timeout=1800).read().decode()
            turn.close()
            if '"processed": 1' in r: st['reindex'].remove(k); save()
            else: errors += 1; log(k, 'indexing failed', r[-300:])
        n += 1; log(k, f'{len(pics)} figures, {new} new descriptions, {errors} errors')
        if out or errors: continue          # look at this document again next time
    st['docs'][k] = doc.stat().st_mtime; save()
st['last'] = time.time(); st['limit_reached'] = out; save(); log('DONE' if not out else 'free daily limit reached, continuing later')

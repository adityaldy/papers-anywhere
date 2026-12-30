#!/usr/bin/env python3
"""Run after EVERY change: python3 ~/tools/selftest.py  Uses throwaway items only and removes them by key, even after a failure."""
import json, os, subprocess, sys, time; sys.dont_write_bytecode = True
H = os.path.expanduser('~') + '/'; sys.path.insert(0, H + 'tools'); os.chdir(H)
import zotero_write as z
bad = 0; cols = []; items = []; T = 'ZQ selftest ' + str(int(time.time()))
def t(name, ok, info=''):
    global bad; bad += not ok; print(('PASS ' if ok else 'FAIL ') + name, '' if ok else info, flush=True)
def refuses(name, f, *a, **k):
    try: r = f(*a, **k)
    except Exception: return t(name, True)
    t(name, False, r)
count = lambda: (len(z.get('items')), len(z.get('collections')))
def erase(kind, k):
    try: v = z.get(f'{kind}/{k}')['version']
    except z.urllib.error.HTTPError as e:
        if e.code == 404: return
        raise
    z._http(z.API + f'{kind}/{k}', None, z._wh(**{'If-Unmodified-Since-Version': str(v)}), 'DELETE')
before = count()
try:
    A, B, C = (T + x for x in ' A| B| C'.split('|'))
    for n, p in ((A, None), (B, A), (C, None)): z.create_collection(n, p); cols.append(z.find_collection(n))
    t('create collections', len(set(cols)) == 3); t('no duplicate collection', z.create_collection(A)['status'] == 'already_exists')
    k = z.add_paper_manual(T, ['Doe, Jane'], '2020', collection=B)['item_key']; items.append(k); n = z.add_note(k, 'one *two*')['note_key']; items.append(n)
    t('add paper and note', z.get('items/' + k)['data']['title'] == T); t('no duplicate paper', z.add_paper_manual(T, ['Doe, Jane'])['status'] == 'already_in_library')
    z.edit_collection(B, new_name=B + '2'); t('rename collection', z.collections()[cols[1]] == f'{A} / {B}2')
    z.edit_collection(B + '2', to_top_level=True); t('move collection', z.collections()[cols[1]] == B + '2'); z.edit_collection(B + '2', new_parent=A)
    refuses('collection into itself refused', z.edit_collection, A, new_parent=B + '2')
    z.edit_paper(k, {'date': '2022'}, ['Roe, Ann'], ['x']); d = z.get('items/' + k)['data']; t('edit paper', d['date'] == '2022' and d['creators'][0]['lastName'] == 'Roe' and any(g['tag'] == 'x' for g in d['tags']), d)
    refuses('protected field refused', z.edit_paper, k, {'collections': 'x'}); refuses('bad key refused', z.trash_item, '../x')
    z.edit_note(n, 'three'); t('edit note', 'three' in z.get('items/' + n)['data']['note'])
    z.put_in_collection(k, C); z.remove_from_collection(k, C); t('file and unfile', z.get('items/' + k)['data']['collections'] == [cols[1]])
    z.trash_collection(A); t('trash collection keeps paper', k in {i['key'] for i in z.get('items')} and cols[0] not in z.collections()); z.restore_from_trash(cols[0]); t('restore collection', cols[1] in z.collections())
    z.trash_item(k); ks = {i['key'] for i in z.get('items')}; t('trash paper', k not in ks and n not in ks); z.restore_from_trash(k); t('restore paper', {k, n} <= {i['key'] for i in z.get('items')})
except Exception as e: t('library tools', False, repr(e))
finally:
    for i in reversed(items): erase('items', i)
    for c in reversed(cols): erase('collections', c)
now = count(); t('library unchanged afterwards', now == before, f'{before} -> {now}')
from zoc import call
r = call('POST', '/mcp/search', {'query': 'research methods', 'limit': 3}, t=90).get('results') or []; t('search finds papers', len(r) > 0)
t('read a paper', call('POST', f"/mcp/documents/{r[0]['item_key']}/read", {}, t=60).get('status') == 'success' if r else False)
s = z.drive_status(); t('Drive status', 'papers_total' in s, s)
g = lambda tool, path: subprocess.run(['python3', '-I', H + 'tools/require_evidence.py'], input='junk', capture_output=True, text=True).returncode
t('evidence check survives bad input', g('', '') == 0)
for f in ('server.py', 'update_all.py', 'build_tree.py', 'backup.py', 'zotero_write.py', 'require_evidence.py', 'describe_figures.py', 'backend_main.py'):
    try: compile(open(H + 'tools/' + f).read(), f, 'exec'); ok = True
    except (SyntaxError, OSError): ok = False
    t('valid ' + f, ok)
print('SELFTEST', 'FAILED: ' + str(bad) if bad else 'ALL PASSED'); sys.exit(bool(bad))

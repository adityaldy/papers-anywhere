#!/usr/bin/env python3
"""Claude Code Stop hook: a cited answer must have Evidence Peek quotes (found word for word in the library)
and a Cited Sources list. Asks Claude to add what is missing, at most twice per answer. Any internal error lets it pass."""
import glob, json, os, re, sys, unicodedata
need_prev = '🔍'
LIB = '@HOME@/papers/library/'; STATE = '@HOME@/run/evidence-hook/'
norm = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).lower())

def peeks(msg):
    """Blockquotes that carry the magnifier sign -> list of quoted strings."""
    out = []
    for block in re.findall(r'(?:^[ \t]*>.*\n?)+', msg, re.M):
        if '🔍' in block:
            for part in re.split(r'(?=🔍)', block)[1:]:
                body = '\n'.join(re.sub(r'^[ \t]*>[ \t]?', '', l) for l in part.splitlines()[1:]) or part
                q = re.findall(r'[“"](.{20,}?)[”"](?=\s|$|[.,;)\]*_])', body, re.S)
                if q: out.append(q)
    return out

def missing_links(msg):
    """For every library paper mentioned: the source-list line whose Zotero / Drive links are absent."""
    out = []
    for f in sorted(set(re.findall(re.escape(LIB) + r'[^)\s"`]+?\.md', msg))):
        try: head = open(f, encoding='utf-8', errors='replace').read(1500)
        except OSError: continue
        m = re.search(r'^> Links: (.+)$', head, re.M); t = re.search(r'^> \*\*(.+)\*\*$', head, re.M)
        if m and any(u not in msg for u in re.findall(r'\((https://[^)]+)\)', m[1])): out.append(f'{t[1] if t else "Paper"}: {m[1]} · [Text version]({f})')
    return out

def check(msg, addendum=False):
    cited = set(re.findall(r'\(\[[^\]]+\]\((' + re.escape(LIB) + r'[^)\s]+)\)', msg)); found = peeks(msg); bad = []
    if not addendum:
        if not cited: return []
        need = min(3, len(cited))
        if len(found) < need: bad.append(f'Evidence Peek: found {len(found)}, need at least {need} (one per key claim, from different papers where possible).')
        if not re.search(r'^#+\s*Cited Sources', msg, re.M | re.I): bad.append('The "## Cited Sources" list with the three links per paper (links.markdown_actions) is missing.')
        L = missing_links(msg)
        if L: bad.append('Cited Sources must give the Zotero, PDF and Text version links for each paper. Write these lines exactly:\n  ' + '\n  '.join(L[:15]))
    elif not found and '🔍' in need_prev: bad.append('There is still no valid Evidence Peek quote.')
    if found:
        texts = [norm(re.sub(r'(?m)^> 🤖.*$', '', open(f, encoding='utf-8', errors='replace').read())) for f in glob.glob(LIB + '*.md')]
        for q in (q for p in found for q in p):
            for frag in re.split(r'\[[^\]]*\]|…|\.\.\.', q):
                n = norm(frag)
                if len(n) >= 15 and not any(n in t for t in texts): bad.append(f'This quote is not word for word in the library text: "{frag.strip()[:160]}"')
    return bad

def main():
    d = json.load(sys.stdin); msg = d.get('last_assistant_message') or ''; active = bool(d.get('stop_hook_active'))
    os.makedirs(STATE, exist_ok=True); f = STATE + re.sub(r'\W', '', d.get('session_id', 'x')); st = json.load(open(f)) if active and os.path.exists(f) else {'n': 0}; n = st['n']
    global need_prev; need_prev = st.get('need', '🔍')
    bad = check(msg, addendum=active) if n < 2 else []
    if active and 0 < n < 2: bad += [f'Still missing under Cited Sources: {x}' for x in st.get('links', []) if x not in msg][:8]
    if active and n == 0: bad = []          # continued by something else, not by this check
    if not bad:
        if os.path.exists(f): os.remove(f)
        return
    links = st.get('links', []) if active else [u for x in missing_links(msg) for u in re.findall(r'\((https://[^)]+)\)', x)]
    json.dump({'n': n + 1, 'links': links, 'need': need_prev if active else '🔍' if any('Evidence Peek' in b or 'word for word' in b for b in bad) else ''}, open(f, 'w'))
    print(json.dumps({'decision': 'block', 'reason': 'Automatic citation check. The user requires this in every cited answer:\n- ' + '\n- '.join(bad[:6]) +
        '\nThe user already sees your answer, so do NOT repeat it. Write only the missing or corrected parts, under the headings "## Evidence Peek" and/or "## Cited Sources". '
        'Copy quotes word for word from read_document or the text version. Format:\n> 🔍 **[Author et al. (Year)](links.read_here), § Section · High confidence**\n> "Exact quote"\n'
        'If a claim turns out not to be supported by the text, say so and correct it.'}))

try: main()
except Exception as e: print('evidence check skipped:', e, file=sys.stderr)

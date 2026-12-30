#!/usr/bin/env python3
"""new-chat.py "Name" "First message"  -> start a separate chat that shows up in the Claude app; prints its link.
new-chat.py --list | new-chat.py --stop ID"""
import glob, json, os, re, subprocess, sys, time
C = '@HOME@/.local/bin/claude'; P = '@HOME@/papers'; MAX = 5
run = lambda *a: subprocess.run([C, *a], cwd=P, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=40)
live = lambda: [x for x in json.loads(run('agents', '--json').stdout) if x.get('kind') == 'background' and x.get('cwd') == P]
a = sys.argv[1:]
if a == ['--list']:
    for x in live(): print(x['id'], '|', x.get('name'), '|', x.get('status'))
elif len(a) == 2 and a[0] == '--stop':
    if a[1] not in [x['id'] for x in live()]: sys.exit('No open chat with that ID. Use --list.')
    r = run('stop', a[1]); print((r.stdout + r.stderr).strip())
elif len(a) == 2 and all(x.strip() and not x.startswith('-') for x in a):
    L = live()
    if len(L) >= MAX: sys.exit(f'Already {len(L)} extra chats open (limit {MAX}). Ask the user which to close:\n' + '\n'.join(f"{x['id']} | {x.get('name')}" for x in L))
    name = re.sub(r'\s+', ' ', a[0]).strip()[:60]
    r = run('--bg', '--permission-mode', 'auto', '--name', name, '--remote-control', name, a[1])
    m = re.search(r'backgrounded\W+([0-9a-f]{8})', re.sub(r'\x1b\[[0-9;]*m', '', r.stdout))
    if not m: sys.exit('Could not start it: ' + (r.stdout + r.stderr)[-300:])
    for _ in range(25):
        time.sleep(1)
        for f in glob.glob(f'@HOME@/.claude/projects/@CLAUDE_PROJECT@/{m[1]}*.jsonl'):
            u = re.search(r'https://claude\.ai/code/session_\w+', open(f, errors='replace').read())
            if u: print(f'Started "{name}" (ID {m[1]}): {u[0]}'); sys.exit()
    print(f'Started "{name}" (ID {m[1]}), but no link yet. It should appear in the session list.')
else: sys.exit(__doc__)

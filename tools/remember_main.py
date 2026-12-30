#!/usr/bin/env python3
"""SessionStart hook: remember the main chat's ID, so a restart reopens it and never a fork or another session."""
import json, os, re, sys
def info(pid):
    cmd = open(f'/proc/{pid}/cmdline', 'rb').read().replace(b'\0', b' ').decode(errors='replace')
    return cmd, int(re.search(r'^PPid:\s+(\d+)', open(f'/proc/{pid}/status').read(), re.M)[1])
def is_main():
    pid = os.getppid()
    for _ in range(6):                       # nearest claude process must have been started by claude-start.sh
        cmd, parent = info(pid)
        if '--remote-control @NAME@' in cmd and re.match(r'\S*claude ', cmd): return 'claude-start.sh' in info(parent)[0]
        if re.match(r'\S*claude ', cmd) or parent <= 1: return False
        pid = parent
    return False
try:
    s = json.load(sys.stdin).get('session_id', '')
    if re.fullmatch(r'[0-9a-f-]{36}', s) and is_main():
        f = '@HOME@/run/main-session'; open(f + '.tmp', 'w').write(s); os.replace(f + '.tmp', f)
except Exception: pass

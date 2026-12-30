#!/usr/bin/env python3
"""agy Stop hook: runs the same citation check as Claude's (require_evidence.py) in agy's hook format."""
import json, os, subprocess, sys
out = {}
try:
    d = json.load(sys.stdin)
    if d.get('terminationReason') in ('NO_TOOL_CALL', '', None) and d.get('fullyIdle', True):
        last = {}; p = os.path.expanduser(d['transcriptPath']); full = p.replace('transcript.jsonl', 'transcript_full.jsonl')
        for l in open(full if os.path.exists(full) else p, encoding='utf-8'):
            x = json.loads(l)
            if x.get('type') == 'PLANNER_RESPONSE' and x.get('content'): last = x
        if last and 'content' not in (last.get('truncated_fields') or []):
            r = subprocess.run([sys.executable, '-I', '@HOME@/tools/require_evidence.py'], capture_output=True, text=True, timeout=15,
                input=json.dumps({'session_id': 'agy' + d.get('conversationId', ''), 'stop_hook_active': bool(d.get('continuationActive')), 'last_assistant_message': last['content']}))
            if r.stdout.strip():
                v = json.loads(r.stdout)
                if v.get('decision') == 'block': out = {'decision': 'continue', 'reason': v['reason']}
except Exception as e: print('check skipped:', e, file=sys.stderr)
print(json.dumps(out))

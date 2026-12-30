#!/usr/bin/env python3
"""agy PreToolUse hook: permission prompts are off, so refuse tool calls that touch key files or change the library system."""
import json, re, sys
KEYS = r'rclone\.conf|\.config/rclone|zotero_key|webdav-pass|openalex\.env|gemini\.env|backend\.auth|\.credentials\.json|\.claude\.json|oauth|antigravity-unified|/environ\b|\bprintenv\b'
CHANGE = r'(\brm\b|\bmv\b|\bdd\b|\bshred\b|\btruncate\b|\btee\b|\bchmod\b|sed\s+-i|find\b.*-delete|>)[^|;&]*(/tools|/run/|/Zotero|/apps/|\.claude|\.gemini|papers/(library|CLAUDE))|rclone\s+(delete|purge|sync|move|config)|systemctl|\bsudo\b|\bcrontab\b'
try:
    d = json.load(sys.stdin); t = d.get('toolCall') or {}; a = t.get('args') or {}
    s = json.dumps(a) if t.get('name') != 'call_mcp_tool' else ''
    if re.search(KEYS, s, re.I): out = {'decision': 'deny', 'reason': 'Blocked: that file holds keys or passwords.'}
    elif t.get('name') == 'run_command' and re.search(CHANGE, str(a.get('CommandLine', ''))): out = {'decision': 'deny', 'reason': 'Blocked: this would change the library system. Use the papers tools, or tell the user to ask the home-lab session.'}
    else: out = {}
except Exception as e: out = {'decision': 'deny', 'reason': f'Safety check failed: {e}'}
print(json.dumps(out))

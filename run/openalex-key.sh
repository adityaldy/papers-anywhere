#!/bin/bash
# Save the OpenAlex API key privately and switch it on.
umask 077; F=$HOME/run/openalex.env
read -rsp "Paste your OpenAlex API key (it stays hidden), then press Enter: " K; echo; K=$(tr -d '[:space:]' <<<"$K")
[[ $K =~ ^[A-Za-z0-9_-]{10,200}$ ]] || { echo "That doesn't look like a key. Nothing was saved."; exit 1; }
C=$(printf 'header = "Authorization: Bearer %s"\n' "$K" | curl -s -m 20 -K - -o /dev/null -w '%{http_code}' https://api.openalex.org/rate-limit)
[ "$C" = 200 ] || { echo "OpenAlex refused the key (code $C). Nothing was saved. If it is new, click the link in OpenAlex's email first."; exit 1; }
printf 'OPENALEX_API_KEY=%s\n' "$K" > "$F"; unset K
python3 - <<'P'
import sys; sys.dont_write_bytecode=True; sys.path.insert(0,'@HOME@/tools')
from zoc import call
k=open('@HOME@/run/openalex.env').read().strip().split('=',1)[1]
try:
    call('POST','/config',{'openalex_api_key':k},30); print('DONE - OpenAlex key saved and active.' if call('GET','/config',t=30).get('has_openalex_api_key') else 'Saved. It becomes active at the next restart.')
except Exception as e: print('Saved. It becomes active at the next restart.', type(e).__name__)
P

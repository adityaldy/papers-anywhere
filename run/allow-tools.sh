#!/bin/bash
# Ask Zotero for permission to add and edit papers. Click "Always Allow" on Zotero's screen (run/screen.sh).
umask 077; Z=http://127.0.0.1:@ZOTERO_PORT@; K=$HOME/tools/zotero_key.json
[ -s "$K" ] && { echo "OK - already allowed"; exit 0; }
SID=$(curl -s -D - -o /dev/null $Z/api/ | tr -d '\r' | awk -F': ' 'tolower($1)=="zotero-server-id"{print $2}')
[ -n "$SID" ] || { echo "Zotero is not answering."; exit 1; }
echo "Click Always Allow on Zotero's screen now..."
curl -s -m 110 -X POST -H 'Content-Type: application/json' -H "Zotero-Server-ID: $SID" -d '{"appName":"paper chat tools"}' $Z/api/local/authorize > "$K.tmp"
python3 -I -c 'import json,sys; assert json.load(open(sys.argv[1]))["key"]' "$K.tmp" 2>/dev/null && mv "$K.tmp" "$K" && echo "OK - allowed" || { rm -f "$K.tmp"; echo "Not allowed. Run this again."; exit 1; }

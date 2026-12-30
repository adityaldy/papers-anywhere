#!/bin/bash
# Create the Google Drive folders once and remember them by ID, so you can move them anywhere in your Drive.
set -euo pipefail; umask 077; R=$HOME/apps/bin/rclone; F=$HOME/tools/drive_folders.json
[ -s "$F" ] && { echo "OK - folders already set up"; exit 0; }
"$R" mkdir "gdrive:Zotero Library"; "$R" mkdir "gdrive:Zotero Sync (don't touch)"
"$R" lsjson gdrive: --dirs-only | python3 -I -c 'import json,sys
d={x["Path"]:x["ID"] for x in json.load(sys.stdin) if x["Path"] in ("Zotero Library","Zotero Sync (don\x27t touch)")}; assert len(d)==2,"folders not found"; json.dump(d,open(sys.argv[1],"w"),indent=1)' "$F"
echo "OK - Drive folders created"

#!/bin/bash
# Rebuild the readable folders and copy changes to Drive (one-way).
set -euo pipefail; umask 077; cd @HOME@/tools
exec 9>.lock; flock -n 9 || { echo "already running"; exit 0; }
python3 -I build_tree.py
ID=$(python3 -I -c "import json;print(json.load(open('drive_folders.json'))['Zotero Library'])")
R="@HOME@/apps/bin/rclone --drive-root-folder-id $ID"
$R sync mirror gdrive: --create-empty-src-dirs --track-renames --transfers 8 --checkers 8 --fast-list --max-delete 60 --drive-pacer-min-sleep 50ms --stats 20s --stats-one-line --stats-log-level NOTICE
$R check mirror gdrive: --fast-list && echo "FINISHED OK"
$R lsjson gdrive: -R --fast-list --no-modtime --no-mimetype > .ids.tmp && python3 -I -c "import json;json.dump({x['Path']:x['ID'] for x in json.load(open('.ids.tmp'))},open('drive_ids.json','w'))"; rm -f .ids.tmp
echo DONE

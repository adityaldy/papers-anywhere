#!/bin/bash
# Remove one person's paper library. Their Zotero account and Google Drive are not touched.
# Usage: sudo ./uninstall.sh --user papers           stops and removes the services, keeps the files
#        sudo ./uninstall.sh --user papers --delete  also deletes the Linux user and /home/papers
set -euo pipefail; [ "$(id -u)" = 0 ] || { echo "run this with sudo"; exit 1; }
[ "${1:-}" = --user ] && [[ ${2:-} =~ ^[a-z][a-z0-9-]{1,30}$ ]] || { sed -n 2,4p "$0"; exit 1; }
U=$2; L=/etc/paper-library/libraries.json; [ -e "/home/$U/.paper-library" ] || { echo "/home/$U was not made by install.sh; nothing removed"; exit 1; }
if [ "${3:-}" = --delete ]; then read -rp "This deletes /home/$U and everything in it. Type $U to confirm: " a; [ "$a" = "$U" ] || { echo "Nothing removed."; exit 1; }; fi
systemctl disable -q --now paper-chat-$U paper-figures-$U.timer paper-update-$U.timer paper-backup@$U.timer 2>/dev/null || true
systemctl stop paper-figures-$U paper-update-$U paper-backup@$U 2>/dev/null || true
systemctl disable -q --now paper-search-$U paper-zotero-$U 2>/dev/null || true
rm -f /etc/systemd/system/paper-{chat,search,zotero,update,figures}-$U.{service,timer} /var/lib/paper-library/system/paper-{chat,search,zotero,update,figures}-$U.{service,timer} /var/lib/paper-library/health-$U.json
python3 -I - "$L" "$U" <<'P'
import json,re,sys
x=json.load(open(sys.argv[1])); x.pop(sys.argv[2],None); json.dump(x,open(sys.argv[1],'w'),indent=1)
p='/etc/paper-library/guard.nft'; s=open(p).read(); open(p,'w').write(''.join(l for l in s.splitlines(True) if f'"{sys.argv[2]}"' not in l))
P
systemctl daemon-reload; systemctl restart paper-library-guard
[ "$(cat $L)" = '{}' ] && systemctl disable -q --now paper-health.timer
if [ "${3:-}" = --delete ]; then loginctl disable-linger "$U" 2>/dev/null || true; pkill -KILL -u "$U" || true; sleep 1; deluser -q --remove-home "$U"; echo "Removed, including /home/$U."; else echo "Removed the services. The files are still in /home/$U."; fi

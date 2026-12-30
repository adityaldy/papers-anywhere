#!/bin/bash
# Sign rclone in to Google Drive. The secret is typed here, never shown or logged.
set -euo pipefail; umask 077
R=@HOME@/apps/bin/rclone; C=@HOME@/.config/rclone/rclone.conf
read -rp  "Client ID: " id; read -rsp "Client secret (hidden while you type/paste): " sec; echo
id=${id//[[:space:]]/}; sec=${sec//[[:space:]]/}
[[ $id == *.apps.googleusercontent.com ]] || { echo "That Client ID should end in .apps.googleusercontent.com. Nothing saved."; exit 1; }
[[ -n $sec ]] || { echo "The secret is empty. Nothing saved."; exit 1; }
mkdir -p "$(dirname "$C")"
printf '[gdrive]\ntype = drive\nclient_id = %s\nclient_secret = %s\nscope = drive.file\n' "$id" "$sec" > "$C"
echo; echo "Open the http://127.0.0.1:53682/... link below in the browser of the computer that holds the SSH tunnel."; echo
"$R" config reconnect gdrive: --auto-confirm
"$R" about gdrive: && echo "DONE - Google Drive is connected."

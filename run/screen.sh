#!/bin/bash
# Show Zotero's virtual screen through the SSH tunnel until you press Ctrl-C. Only this server can reach it, and it has a one-time password.
umask 077; P=$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n'); F=$(mktemp); trap 'rm -f "$F"' EXIT
x11vnc -storepasswd "$P" "$F" >/dev/null 2>&1
echo "Open vnc://127.0.0.1:5901 (Mac: Finder > Go > Connect to Server; others: any VNC viewer). Password: $P"
echo "Press Ctrl-C here when you are finished."
x11vnc -display :@DISPLAY@ -auth "$HOME/run/xauth" -localhost -no6 -rfbport 5901 -rfbauth "$F" -forever -noxdamage -quiet >/dev/null 2>&1

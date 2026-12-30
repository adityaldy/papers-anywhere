#!/bin/bash
# All sign-ins, one after another. Safe to run again: finished steps are skipped.
export PATH=$HOME/.local/bin:$PATH; cd "$HOME/papers"; bad=
signed() { grep -q 'extensions.zotero.sync.server.username", "..*"' "$HOME/.zotero/server/prefs.js" 2>/dev/null; }
echo; echo "== 1 of 4: Zotero"
if signed && [ -s "$HOME/tools/zotero_key.json" ]; then echo "OK - already done"; else
 echo "In Zotero: Edit > Settings > Sync, sign in, close the settings and press the green sync arrow."
 echo "Zotero's sign-in link is also written to run/links.txt, so you can open it in your own browser."; rm -f "$HOME/run/links.txt"
 "$HOME/run/screen.sh" & S=$!; trap 'kill $S 2>/dev/null' EXIT; sleep 3
 for i in $(seq 300); do signed && break; [ -s "$HOME/run/links.txt" ] && [ -z "$L" ] && { L=$(head -1 "$HOME/run/links.txt"); echo "Sign-in link: $L"; }; sleep 3; done
 signed && echo "OK - signed in to Zotero" && "$HOME/run/allow-tools.sh" || bad+=" Zotero"; rm -f "$HOME/run/links.txt"; pkill -P $S 2>/dev/null; kill $S 2>/dev/null; fi
echo; echo "== 2 of 4: Google Drive (docs/setup.md explains the Client ID)"
if grep -q '^token' "$HOME/.config/rclone/rclone.conf" 2>/dev/null; then echo "OK - already connected"; else "$HOME/run/drive-login.sh" || bad+=" Drive"; fi
grep -q '^token' "$HOME/.config/rclone/rclone.conf" 2>/dev/null && { "$HOME/run/drive-folders.sh" || bad+=" Drive-folders"; }
echo; echo "== 3 of 4: Claude (a paid plan is needed for Remote Control)"
if claude auth status 2>/dev/null | grep -q '"loggedIn": true'; then echo "OK - already signed in"; else claude auth login && echo "OK - Claude" || bad+=" Claude"; fi
echo; echo "== 4 of 4: Claude's first-run questions"
if [ -s "$HOME/run/main-session" ]; then echo "OK - already done"; else echo "Claude opens now. Choose a theme, trust the folder, then type /exit."; read -rp "Press Enter to continue " _; claude; fi
[ -s "$HOME/run/main-session" ] || tmux kill-session -t chat 2>/dev/null  # the service reopens it, now signed in
echo; [ -z "$bad" ] && echo "ALL DONE. The chat \"@NAME@\" appears in your Claude app within a minute." || echo "Not finished:$bad. Run this again to retry only these."

#!/bin/bash
# Save a free Gemini API key for figure descriptions. The key is never shown.
umask 077; echo; echo "Paste the Gemini API key, then press Enter (it stays hidden):"; read -rs K; echo
K=$(printf %s "$K" | tr -d '[:space:]'); [ ${#K} -ge 20 ] || { echo "That does not look like a key. Nothing was saved."; exit 1; }
C=$(printf 'header = "x-goog-api-key: %s"\n' "$K" | curl -s -m 20 -K - -o /dev/null -w '%{http_code}' 'https://generativelanguage.googleapis.com/v1beta/models?pageSize=1')
[ "$C" = 200 ] || { echo "Google did not accept this key (code $C). Nothing was saved."; exit 1; }
printf 'GEMINI_API_KEY=%s\n' "$K" > ~/run/gemini.env
echo "DONE - Gemini key saved. Figure descriptions start within 10 minutes."

#!/bin/bash
# Save the healthchecks.io ping address. Run with sudo.
set -e; umask 077; read -rp "Paste the ping URL and press Enter: " U
[[ "$U" =~ ^https://hc-ping\.com/[A-Za-z0-9/_-]{20,100}$ ]] || { echo "That does not look like a hc-ping.com address. Nothing saved."; exit 1; }
curl -fsS -m 15 -o /dev/null "$U" || { echo "healthchecks.io did not accept it. Nothing saved."; exit 1; }
printf '%s\n' "$U" > /etc/paper-library/ping-url; echo "DONE - alerts are on."

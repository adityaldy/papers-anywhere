#!/bin/bash
# OPTIONAL. Zotero file sync through your own Google Drive: a small password-protected WebDAV server (rclone) on Google Cloud Run.
# Run on the server, as someone with sudo and a signed-in gcloud. Usage: cloud/deploy-webdav.sh LINUX_USER GCP_PROJECT [REGION]
# It is public but needs the password. It uses paid-capable services: set a budget alert. Small personal use normally fits the free tier.
set -euo pipefail; umask 077; U=${1:?Linux user}; P=${2:?project}; R=${3:-us-west1}; N=zotero-webdav-$U; SA=$N@$P.iam.gserviceaccount.com; H=/home/$U
[[ $U =~ ^[a-z][a-z0-9-]{1,12}$ ]] || { echo "For this script the Linux user name may have at most 13 characters."; exit 1; }
ID=$(sudo cat "$H/tools/drive_folders.json" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["Zotero Sync (don\x27t touch)"])')
gcloud services enable run.googleapis.com secretmanager.googleapis.com drive.googleapis.com --project "$P"
gcloud iam service-accounts describe "$SA" --project "$P" >/dev/null 2>&1 || gcloud iam service-accounts create "$N" --project "$P" --display-name "Zotero WebDAV $U"
sudo test -s "$H/run/webdav-pass" || python3 -I -c 'import secrets; print(secrets.token_urlsafe(24),end="")' | sudo -u "$U" sh -c "umask 077; cat > $H/run/webdav-pass"
put() { gcloud secrets describe "$1" --project "$P" >/dev/null 2>&1 || gcloud secrets create "$1" --project "$P" --replication-policy automatic; gcloud secrets versions add "$1" --project "$P" --data-file=- >/dev/null
  gcloud secrets add-iam-policy-binding "$1" --project "$P" --member "serviceAccount:$SA" --role roles/secretmanager.secretAccessor >/dev/null; }
sudo cat "$H/run/webdav-pass" | put "$N-pass"; sudo cat "$H/.config/rclone/rclone.conf" | put "$N-rclone"; sleep 10
gcloud run deploy "$N" --project "$P" --region "$R" --image docker.io/rclone/rclone:1.76.1 --port 8080 --service-account "$SA" \
 --args="serve,webdav,gdrive:,--addr,:8080,--config,/secrets/rclone.conf,--drive-root-folder-id,$ID,--vfs-cache-mode,off,--dir-cache-time,10s,--poll-interval,0,--disable-dir-list" \
 --set-env-vars RCLONE_USER=zotero --set-secrets "RCLONE_PASS=$N-pass:latest,/secrets/rclone.conf=$N-rclone:latest" \
 --allow-unauthenticated --min-instances 0 --max-instances 1 --memory 512Mi --cpu 1 --timeout 600 --quiet
echo; echo "In Zotero > Settings > Sync > File Syncing choose WebDAV on every device, and also on the server (run/screen.sh):"
echo "  URL       $(gcloud run services describe "$N" --project "$P" --region "$R" --format='value(status.url)')   (Zotero adds /zotero)"
echo "  Username  zotero"; echo "  Password  sudo cat $H/run/webdav-pass"

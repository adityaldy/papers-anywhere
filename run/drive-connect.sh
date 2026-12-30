#!/bin/bash
# Reuses the saved client ID/secret; only does the browser sign-in.
R=@HOME@/apps/bin/rclone
"$R" config reconnect gdrive: --auto-confirm && "$R" about gdrive: && echo "DONE - Google Drive is connected."

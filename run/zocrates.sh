#!/bin/bash
[ -f "$HOME/run/openalex.env" ] && { set -a; . "$HOME/run/openalex.env"; set +a; }
cd @HOME@/Zotero/zocrates-data; umask 077
export ZOTERO_DATA_DIR=@HOME@/Zotero BACKEND_PORT=@BACKEND_PORT@ OMP_NUM_THREADS=2 PATH=@HOME@/apps/bin:/usr/bin:/bin
exec nice -n 10 @HOME@/apps/zocrates/.venv/bin/python @HOME@/tools/backend_main.py run

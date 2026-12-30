#!/bin/bash
exec xvfb-run -n @DISPLAY@ -f @HOME@/run/xauth -s "-screen 0 1280x800x24 -nolisten tcp -fbdir @HOME@/run/fb" @HOME@/apps/zotero/zotero-bin -app @HOME@/apps/zotero/app/application.ini -profile @HOME@/.zotero/server -datadir @HOME@/Zotero

#!/bin/bash
# Save a version of the setup (no keys, no library). Usage: save-version.sh "what changed"
# Look: git --git-dir=$HOME/.setup.git --work-tree=$HOME log --stat
cd "$HOME"; umask 077; G="git --git-dir=$HOME/.setup.git --work-tree=$HOME"
[ -d .setup.git ] || { git init -q --bare .setup.git; $G config user.name setup; $G config user.email setup@localhost; $G config status.showUntrackedFiles no; }
$G add -f tools/*.py tools/*.sh run/*.sh run/*.py papers/CLAUDE.md papers/.claude papers/.mcp.json .gemini/GEMINI.md .gemini/config/mcp_config.json .gemini/config/hooks.json .gemini/config/skills .gemini/antigravity-cli/settings.json Zotero/zocrates-data/zocrates_config.json 2>/dev/null
for f in tools/*.py tools/*.sh run/*.sh run/*.py papers/CLAUDE.md papers/.claude papers/.mcp.json .gemini/GEMINI.md .gemini/config/mcp_config.json .gemini/config/hooks.json .gemini/config/skills .gemini/antigravity-cli/settings.json; do [ -e "$f" ] && $G add -f "$f"; done
$G diff --cached --quiet && echo "no changes" || { $G commit -qm "${1:-automatic}" && $G log --oneline -1; }

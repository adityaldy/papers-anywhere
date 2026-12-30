#!/bin/bash
# Set up one person's paper library on Ubuntu 24.04 (ARM64 or x86-64). Run it again with another --user for a second person.
# Usage: sudo ./install.sh --user papers [--name Papers] [--zotero-port 23119] [--backend-port 8765] [--display 99] [--open-url URL]
set -euo pipefail
ZOTERO=11.0; ZOCRATES=v0.96.0; RCLONE=v1.76.1; UV=0.14.0; TORCH=2.14.1; TORCHVISION=0.29.1
OPEN_URL=https://adityaldy.github.io/papers-anywhere/open.html#
U=; NAME=Papers; ZP=23119; BP=8765; DN=99
while [ $# -gt 0 ]; do case "$1" in
  --user) U=$2;; --name) NAME=$2;; --zotero-port) ZP=$2;; --backend-port) BP=$2;; --display) DN=$2;; --open-url) OPEN_URL=$2;;
  *) sed -n 2,3p "$0"; exit 1;; esac; shift 2; done
die() { echo "STOP: $*" >&2; exit 1; }
say() { echo; echo "== $*"; }
[ "$(id -u)" = 0 ] || die "run this with sudo"
[[ $U =~ ^[a-z][a-z0-9-]{1,30}$ ]] || die "give a short lowercase name with --user"
[[ $NAME =~ ^[A-Za-z0-9\ _-]{1,30}$ ]] || die "--name may hold letters, digits, spaces, - and _"
[[ $ZP$BP$DN =~ ^[0-9]+$ ]] || die "ports and display must be numbers"
[[ $OPEN_URL =~ ^https://[A-Za-z0-9./_#-]+$ ]] || die "--open-url must be an https address"
grep -q "^VERSION_ID=\"24.04\"" /etc/os-release || echo "Note: only tested on Ubuntu 24.04."
case $(uname -m) in aarch64) A=arm64; RA=arm64; UA=aarch64;; x86_64) A=x86_64; RA=amd64; UA=x86_64;; *) die "unsupported processor";; esac
[ "$(awk '/MemTotal/{print int($2/1e6)}' /proc/meminfo)" -ge 7 ] || die "at least 8 GB of memory is needed"
H=/home/$U; HERE=$(cd "$(dirname "$0")" && pwd); L=/etc/paper-library/libraries.json
if [ -d "$H" ] && [ ! -e "$H/.paper-library" ]; then die "user $U already exists; choose a new name"; fi
[ -s $L ] && python3 -I - "$L" "$U" "$ZP" "$BP" "$DN" <<'P'
import json,sys
l,u,z,b,d=sys.argv[1:]
for k,v in json.load(open(l)).items():
    if k!=u and ({v['zp'],v['bp']}&{int(z),int(b)} or v.get('display')==int(d)): sys.exit(f'STOP: {k} already uses one of these ports or this display. Choose others, for example --zotero-port 23129 --backend-port 8775 --display 98')
P

say "Ubuntu packages"
export DEBIAN_FRONTEND=noninteractive; apt-get update -q >/dev/null
apt-get install -yq --no-install-recommends curl git unzip zstd xz-utils tmux nftables python3 xauth xvfb x11vnc poppler-utils libgtk-3-0t64 libdbus-glib-1-2 libxt6t64 libasound2t64 libx11-xcb1 libxtst6 >/dev/null

say "User $U"
id "$U" >/dev/null 2>&1 || adduser --disabled-password --comment "" "$U" >/dev/null
chmod 700 "$H"; as() { runuser -u "$U" -- env HOME="$H" PATH="$H/apps/bin:$H/.local/bin:/usr/bin:/bin" "$@"; }
touch "$H/.paper-library"
as mkdir -p "$H"/{apps/bin,apps/dl,run/fb,run/evidence-hook,tools,tmp,papers/library,papers/.claude/skills/zocrates-research,Zotero/zocrates-data,.zotero/server,.config/rclone,.local/share/applications}

say "Programs (downloads about 3 GB, 5 to 15 minutes)"
as bash -s <<P
set -euo pipefail; umask 077; cd ~/apps/dl
if [ ! -x ~/apps/zotero/zotero-bin ]; then curl -sfL -o z.tar.xz https://download.zotero.org/client/release/$ZOTERO/Zotero-${ZOTERO}_linux-$A.tar.xz; tar -xJf z.tar.xz; rm -rf ~/apps/zotero; mv Zotero_linux-$A ~/apps/zotero; rm z.tar.xz; fi
if [ ! -x ~/apps/bin/rclone ]; then F=rclone-$RCLONE-linux-$RA.zip; curl -sfLO https://downloads.rclone.org/$RCLONE/\$F; curl -sfL https://downloads.rclone.org/$RCLONE/SHA256SUMS | grep " \$F\$" | sha256sum -c --quiet -; unzip -qoj \$F '*/rclone' -d ~/apps/bin; chmod 700 ~/apps/bin/rclone; rm \$F; fi
if [ ! -x ~/apps/bin/uv ]; then F=uv-$UA-unknown-linux-gnu.tar.gz; B=https://github.com/astral-sh/uv/releases/download/$UV; curl -sfLO \$B/\$F; echo "\$(curl -sfL \$B/\$F.sha256 | cut -d' ' -f1)  \$F" | sha256sum -c --quiet -; tar -xzf \$F; install -m 700 uv-$UA-unknown-linux-gnu/uv ~/apps/bin/uv; rm -r \$F uv-$UA-unknown-linux-gnu; fi
[ -d ~/apps/zocrates ] || git -c advice.detachedHead=false clone -q --depth 1 --branch $ZOCRATES https://github.com/alexplaka/Zocrates ~/apps/zocrates
P
if [ ! -e "$H/apps/zocrates/.venv/.complete" ]; then as bash -s <<P
set -euo pipefail; umask 077; cd ~/apps/zocrates
uv export -q --frozen --no-dev --no-emit-project --no-annotate --no-header -o ../dl/all.txt
python3 -I - <<'Q'
# PyTorch comes from its own CPU-only index, so the NVIDIA packages are not needed
import re
s=open('../dl/all.txt').read(); blocks=re.split(r'\n(?=[A-Za-z0-9])',s)
open('../dl/req.txt','w').write('\n'.join(b for b in blocks if not re.match(r'(torch|torchvision|triton|nvidia-[\w-]+|cuda-[\w-]+)\b\s*(==|\[)',b)))
Q
uv venv -q --allow-existing --python 3.13 .venv
uv pip install -q --python .venv torch==$TORCH torchvision==$TORCHVISION --index-url https://download.pytorch.org/whl/cpu
uv pip install -q --python .venv --no-deps --require-hashes -r ../dl/req.txt
uv pip install -q --python .venv --no-deps -e .
.venv/bin/python -c "import torch,chromadb,docling,zocrates"; touch .venv/.complete
P
fi
[ -x "$H/.local/bin/claude" ] || as bash -c 'umask 077; curl -fsSL https://claude.ai/install.sh -o ~/apps/dl/claude-install.sh && bash ~/apps/dl/claude-install.sh >/dev/null'

say "Tools, chat rules and settings"
render() { # template, target, mode, owner
  sed -e "s#@HOME@#$H#g; s#@USER@#$U#g; s#@NAME@#$NAME#g; s#@ZOTERO_PORT@#$ZP#g; s#@BACKEND_PORT@#$BP#g; s#@DISPLAY@#$DN#g; s|@OPEN_URL@|$OPEN_URL|g; s#@CLAUDE_PROJECT@#-home-$U-papers#g" "$1" > "$2.new"
  chown "$4:$4" "$2.new"; chmod "$3" "$2.new"; mv "$2.new" "$2"; }
for f in "$HERE"/tools/*; do [ "${f##*/}" = health.py ] || render "$f" "$H/tools/${f##*/}" 700 "$U"; done
for f in "$HERE"/run/*; do [ "${f##*/}" = set-alert.sh ] || render "$f" "$H/run/${f##*/}" 700 "$U"; done
render "$HERE/chat/CLAUDE.md" "$H/papers/CLAUDE.md" 600 "$U"; render "$HERE/chat/settings.json" "$H/papers/.claude/settings.json" 600 "$U"
render "$HERE/chat/SKILL.md" "$H/papers/.claude/skills/zocrates-research/SKILL.md" 600 "$U"
as bash -s <<P
umask 077; export PATH=\$HOME/.local/bin:\$PATH
printf 'user_pref("extensions.zotero.httpServer.localAPI.enabled", true);\nuser_pref("extensions.zotero.httpServer.port", $ZP);\n' > ~/.zotero/server/user.js
[ -e ~/Zotero/zocrates-data/zocrates_config.json ] || echo '{"enable_vlm_captioning": false, "document_converter_id": "docling_local", "embedding_provider": "local", "docling_mode": "fast", "conversion_timeout_seconds": 14400}' > ~/Zotero/zocrates-data/zocrates_config.json
printf '[Desktop Entry]\nType=Application\nName=Link catcher\nExec=$H/run/catch-link.sh %%u\nMimeType=x-scheme-handler/http;x-scheme-handler/https;text/html;\nNoDisplay=true\n' > ~/.local/share/applications/link-catcher.desktop
printf '[Default Applications]\nx-scheme-handler/http=link-catcher.desktop\nx-scheme-handler/https=link-catcher.desktop\ntext/html=link-catcher.desktop\n' > ~/.config/mimeapps.list
cd ~/papers; claude mcp get papers >/dev/null 2>&1 || claude mcp add papers --scope user -e ZOTERO_DATA_DIR=$H/Zotero -e ZOCRATES_BACKEND_URL=http://127.0.0.1:$BP -- $H/apps/zocrates/.venv/bin/python $H/tools/server.py >/dev/null
P

say "Services"
mkdir -p /etc/paper-library /usr/local/lib/paper-library /var/lib/paper-library/system; chmod 700 /etc/paper-library; touch /var/lib/paper-library/convert.lock
install -m 755 "$HERE/tools/health.py" "$HERE/run/set-alert.sh" /usr/local/lib/paper-library/
python3 -I - "$L" "$U" "$ZP" "$BP" "$DN" <<'P'
import json,os,sys
l,u,z,b,d=sys.argv[1:]; x=json.load(open(l)) if os.path.exists(l) else {}
n=x.get(u,{}).get('n') or max([v['n'] for v in x.values()] or [0])+1
x[u]=dict(n=n,z=f'paper-zotero-{u}',b=f'paper-search-{u}',up=f'paper-update-{u}',c=f'paper-chat-{u}',zp=int(z),bp=int(b),display=int(d)); json.dump(x,open(l,'w'),indent=1)
r='\n'.join(f'    oifname "lo" tcp dport {{ {v["zp"]}, {v["bp"]} }} meta skuid != {{ "root", "{k}" }} reject with tcp reset' for k,v in x.items())
open('/etc/paper-library/guard.nft','w').write(f'table inet paper_library\ndelete table inet paper_library\ntable inet paper_library {{\n  chain out {{\n    type filter hook output priority 0; policy accept;\n{r}\n  }}\n}}\n')
P
for f in "$HERE"/system/*; do t=${f##*/}; render "$f" "/etc/systemd/system/${t/USER/$U}" 644 root; cp "/etc/systemd/system/${t/USER/$U}" /var/lib/paper-library/system/; done
systemctl daemon-reload; systemctl enable -q paper-library-guard; systemctl restart paper-library-guard
systemctl enable -q paper-zotero-$U paper-search-$U paper-chat-$U; systemctl restart paper-zotero-$U paper-search-$U paper-chat-$U
systemctl enable -q --now paper-update-$U.timer paper-figures-$U.timer paper-backup@$U.timer paper-health.timer
for i in $(seq 60); do curl -s -m 2 -o /dev/null http://127.0.0.1:$ZP/connector/ping && Z=1 && break; sleep 2; done; [ "${Z:-}" = 1 ] || die "Zotero did not start; see: journalctl -u paper-zotero-$U"

cat <<T

INSTALLED. Now sign in, from your own computer (the tunnel shows Zotero's screen and finishes the Google sign-in):

  ssh -t -L 5901:127.0.0.1:5901 -L 53682:127.0.0.1:53682 YOU@YOUR-SERVER "sudo -iu $U $H/run/signin.sh"

Optional: free email alerts   sudo /usr/local/lib/paper-library/set-alert.sh
          OpenAlex key        sudo -iu $U $H/run/openalex-key.sh
          figure descriptions sudo -iu $U $H/run/gemini-key.sh
T

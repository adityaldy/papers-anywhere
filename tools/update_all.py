#!/usr/bin/env python3
"""One update pass: convert new/changed papers, refresh notes + search index, then update Google Drive. Safe to interrupt."""
import fcntl, json, os, subprocess, sys, time, urllib.request as u
from zoc import call
os.chdir('@HOME@/tools')
lock = open('.update.lock', 'w')
try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError: sys.exit(0)
log = lambda *a: print(*a, flush=True)
API = 'http://127.0.0.1:@ZOTERO_PORT@/api/users/0/'; ST = '@HOME@/Zotero/storage/'
for _ in range(60):
    try: u.urlopen('http://127.0.0.1:@ZOTERO_PORT@/connector/ping', timeout=3); call('GET', '/status', t=5); break
    except Exception: time.sleep(3)
else: sys.exit('Zotero or Zocrates is not answering')
import hashlib, signal
def progress(**k):
    """What the health check reads: when something last moved, and since when Drive has been failing."""
    try: d = json.load(open('progress.json'))
    except (OSError, ValueError): d = {}
    d.update(t=time.time(), **k); json.dump(d, open('progress.json.tmp', 'w')); os.replace('progress.json.tmp', 'progress.json'); return d
def backend():
    """The converter's process id and memory in MB (including swapped-out memory)."""
    for d in os.listdir('/proc'):
        try:
            if d.isdigit() and os.stat('/proc/' + d).st_uid == os.getuid() and b'zocrates.fast_api_app' in open(f'/proc/{d}/cmdline', 'rb').read().replace(b'backend_main.py run', b'zocrates.fast_api_app').replace(b'backend_main.py\0run', b'zocrates.fast_api_app'):
                return int(d), sum(int(l.split()[1]) for l in open(f'/proc/{d}/status') if l.startswith(('VmRSS', 'VmSwap'))) // 1024
        except (OSError, ValueError): pass
    return None, 0
def fresh(why):
    """Stop the converter; systemd starts it again. Ends work left over from a timeout and frees its memory."""
    pid, mb = backend(); log(f'restarting the converter ({why}, {mb} MB)')
    if pid:
        os.kill(pid, signal.SIGTERM)
        for _ in range(20):
            time.sleep(1)
            if not os.path.exists(f'/proc/{pid}'): break
        else: os.kill(pid, signal.SIGKILL)
    for _ in range(60):
        time.sleep(3)
        try: call('GET', '/status', t=5); return
        except Exception: pass
def look():
    """Read the library: its files, smallest first, and a fingerprint that changes when anything in it does."""
    items = [i['data'] for i in json.load(u.urlopen(API + 'items', timeout=60))]
    if not items: sys.exit('Zotero returned an empty library; stopping')
    files = sorted((os.path.getsize(p), d['key'], d.get('contentType')) for d in items
        if d['itemType'] == 'attachment' and d.get('filename') and os.path.isfile(p := ST + d['key'] + '/' + d['filename']))
    fp = hashlib.sha256(json.dumps([sorted(json.dumps(d, sort_keys=True) for d in items), files, u.urlopen(API + 'collections').read().decode()]).encode()).hexdigest()
    return files, fp
files, fp = look(); was = progress(doing='checking the library')
state = json.load(open('state.json')) if os.path.exists('state.json') else {}
if state.get('fp') == fp and not state.get('retry'): sys.exit(0)
def drive():
    p = subprocess.run(['./update_drive.sh'], capture_output=True, text=True); log('drive:', (p.stdout + p.stderr).strip().splitlines()[-1:]); ok = p.returncode == 0; progress(drive_failing_since=None if ok else was.get('drive_failing_since') or time.time()); return ok
if state.get('drive_fp') != fp and drive(): state['drive_fp'] = fp; json.dump(state, open('state.json', 'w'))
done = state.setdefault('done', {}); fails = state.setdefault('fails', {})
todo = [f for f in files if done.get(f[1]) != f[0] and fails.get(f[1], 0) < 3]
todo.sort(key=lambda f: (fails.get(f[1], 0), f[0]))  # files that failed before go last
log(f'{len(todo)} files to convert, {len(files) - len(todo)} already done or given up')
for n, (size, key, ct) in enumerate(todo, 1):
    turn = open('/var/lib/paper-library/convert.lock'); fcntl.flock(turn, fcntl.LOCK_EX)  # one conversion at a time on this server
    t = time.time(); progress(doing=f'converting file {n} of {len(todo)}')
    try:
        o = call('POST', '/convert/' + key, {'force': False}, t=15000); ok = o.get('status') in ('success', 'skipped'); msg = o.get('status')
    except Exception as e: ok = False; msg = str(e)[:100] + ((' ' + e.read().decode()[:200]) if hasattr(e, 'read') else '')
    if ok: done[key] = size; fails.pop(key, None)
    else: fails[key] = fails.get(key, 0) + 1
    json.dump(state, open('state.json.tmp', 'w')); os.replace('state.json.tmp', 'state.json')
    if not ok and time.time() - t > 600: fresh('a file timed out')
    elif backend()[1] > 2200: fresh('using a lot of memory')
    turn.close(); time.sleep(1)
    log(f'[{n}/{len(todo)}] {key} {size/1e6:.1f}MB {time.time()-t:.0f}s {msg}')
    if n < len(todo):
        try: changed = look()[1] != fp
        except (OSError, ValueError): changed = False
        if changed:  # something was added meanwhile: start over, so Drive is updated now and small new papers go first
            log('library changed, starting a new pass'); lock.close(); os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])
progress(doing='refreshing the search index')
try: call('POST', '/sync', {}, t=7200); synced = True; log('notes and index refreshed')
except Exception as e: synced = False; log('sync failed:', e)
if todo and backend()[1] > 1400: fresh('conversion finished')
state['retry'] = (not synced) or state.get('drive_fp') != fp or any(v < 3 for v in fails.values()); state['fp'] = fp
json.dump(state, open('state.json', 'w')); log('PASS COMPLETE, given up on:', [k for k, v in fails.items() if v >= 3])

#!/usr/bin/env python3
"""Nightly: pack this library's setup and converted text, upload to the user's own Drive, check it, keep 7 daily + 3 monthly."""
import fcntl, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, time
H = os.path.expanduser('~') + '/'; os.umask(0o077); os.chdir(H); D = 'gdrive:'; FOLDER = "Zotero Backup (don't touch)"
R = [H + 'apps/bin/rclone', '--retries', '3']; KEEP = {'daily': 7, 'monthly': 3}
SECRET = re.compile(r'(zotero_key\.json|webdav-pass|openalex\.env|gemini\.env|xauth|backend\.auth|vnc[^/]*|\.credentials[^/]*|[^/]*oauth[^/]*|rclone\.conf|[^/]*\.log|\.lock|\.update\.lock)$')
SKIP = re.compile(r'(^|/)(mirror|fb|__pycache__|staging|logs)(/|$)')
def rc(*a): return subprocess.run([*R, *a], capture_output=True, text=True, check=True, timeout=1500).stdout
def folder():
    p = H + 'tools/drive_folders.json'; d = json.load(open(p))
    if FOLDER not in d:
        rc('mkdir', D + FOLDER); d[FOLDER] = next(x['ID'] for x in json.loads(rc('lsjson', D, '--dirs-only')) if x['Path'] == FOLDER)
        json.dump(d, open(p + '.tmp', 'w'), indent=1); os.replace(p + '.tmp', p)
    R.extend(['--drive-root-folder-id', d[FOLDER]])
def pack(tmp):
    s = tmp + '/s/'; os.mkdir(s); n = 0
    src = ['.setup.git', 'tools', 'run', 'papers', 'Zotero/zocrates-data', '.gemini/config', '.gemini/GEMINI.md', '.gemini/antigravity-cli/settings.json', '/var/lib/paper-library/system']
    for x in src:
        full = x if x[0] == '/' else H + x
        for r, ds, fs in (os.walk(full) if os.path.isdir(full) else [(os.path.dirname(full), [], [os.path.basename(full)])]):
            rel = os.path.relpath(r, '/' if x[0] == '/' else H); ds[:] = [d for d in ds if not SKIP.search(d)]
            for f in fs:
                a = f'{r}/{f}'
                if SECRET.search(f) or os.path.islink(a) or not os.path.isfile(a) or f.endswith(('-wal', '-shm', '-journal')): continue
                b = f'{s}{rel}/{f}'; os.makedirs(os.path.dirname(b), exist_ok=True); n += 1
                if f.endswith(('.db', '.sqlite3')): copydb(a, b)
                else:
                    try: os.link(a, b) if x == 'Zotero/zocrates-data' and 'corpus' in rel else shutil.copy2(a, b)
                    except OSError: shutil.copy2(a, b)
    os.makedirs(s + 'Zotero', exist_ok=True); copydb(H + 'Zotero/zotero.sqlite', s + 'Zotero/zotero.sqlite'); out = tmp + '/b.tar.zst'
    subprocess.run(['nice', '-n', '15', 'tar', '-C', s, '-I', 'zstd -3 -T1', '-cf', out, '.'], check=True); return out, n + 1
def copydb(a, b):
    """A consistent copy of a database in use. Zotero locks its own, so that file is copied while no write is open, then checked."""
    for _ in range(20):
        if os.path.exists(b): os.unlink(b)
        if a.endswith('zotero.sqlite'):
            # recent changes sit in the -wal file: copy both, and only accept a moment when neither changed
            sig = lambda: [(os.stat(a + x).st_mtime_ns, os.path.getsize(a + x)) if os.path.exists(a + x) else None for x in ('', '-wal', '-journal')]
            was = sig()
            if was[2] and was[2][1]: time.sleep(1); continue
            if os.path.exists(b + '-wal'): os.unlink(b + '-wal')
            shutil.copy2(a, b)
            if was[1]: shutil.copy2(a + '-wal', b + '-wal')
            if sig() != was: continue
            y = sqlite3.connect(b); y.execute('pragma wal_checkpoint(truncate)'); y.execute('pragma journal_mode=delete'); y.close()
        else:
            x = sqlite3.connect(f'file:{a}?mode=ro', uri=True, timeout=30); x.execute('select count(*) from sqlite_master'); y = sqlite3.connect(b); x.backup(y); x.close(); y.close()
        y = sqlite3.connect(b); r = [x[0] for x in y.execute('pragma quick_check')]; y.close()
        # a full-text index written by another SQLite version is reported like this; its text is intact and it can be rebuilt
        if all(x == 'ok' or x.startswith('malformed inverted index for FTS5') for x in r): return
        time.sleep(1)
    raise RuntimeError('no good database copy: ' + os.path.basename(a))
def main():
    lock = open('/var/lib/paper-library/convert.lock'); end = time.time() + 5 * 3600
    while True:  # not while a paper is being converted
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); break
        except OSError:
            if time.time() > end: sys.exit('conversion never paused; will try again tomorrow')
            time.sleep(0.2)
    subprocess.run([H + 'run/save-version.sh', 'nightly'], capture_output=True)
    for d in os.listdir(H + 'Zotero'):  # left by an interrupted run
        if d.startswith('backup-') and time.time() - os.path.getmtime(H + 'Zotero/' + d) > 60: shutil.rmtree(H + 'Zotero/' + d)
    with tempfile.TemporaryDirectory(prefix='backup-', dir=H + 'Zotero') as tmp:
        out, n = pack(tmp); lock.close(); folder()
        md5 = hashlib.md5(open(out, 'rb').read()).hexdigest(); size = os.path.getsize(out); names = ['daily-' + time.strftime('%Y-%m-%d') + '.tar.zst']; mon = 'monthly-' + time.strftime('%Y-%m') + '.tar.zst'
        if mon not in rc('lsf', D).split('\n'): names.append(mon)
        for x in names: rc('copyto', out, D + x)
    have = {x['Path']: x.get('Hashes', {}).get('md5') for x in json.loads(rc('lsjson', D, '--files-only', '--hash'))}
    if any(have.get(x) != md5 for x in names): sys.exit('the uploaded copy does not match')
    for kind, k in KEEP.items():  # only now, and only files with exactly our own names
        for x in sorted((f for f in have if re.fullmatch(kind + r'-\d{4}-\d\d(-\d\d)?\.tar\.zst', f)), reverse=True)[k:]: rc('deletefile', D + x); print('removed old', x)
    json.dump({'t': time.time(), 'file': names[0], 'files': n, 'size': size}, open(H + 'tools/backup.json', 'w')); print('BACKUP OK', names, n, 'files', round(size / 1e6), 'MB')
if __name__ == '__main__': main()

#!/usr/bin/python3 -I
"""Every 10 minutes: test that every paper library really works, restart only what is frozen, report the rest.
Reports go to /var/lib/paper-library/health-<user>.json (chat) and, if /etc/paper-library/ping-url exists, to that address.
Options: --dry (test only: no restarts, no ping, no saved strikes)."""
import json, os, pwd, re, shutil, sqlite3, subprocess, sys, tempfile, time, urllib.request as u
V = '/var/lib/paper-library/'; DRY = '--dry' in sys.argv; NOW = time.time()
LIBS = json.load(open('/etc/paper-library/libraries.json'))  # written by install.sh: {user: {n, z, b, up, c, zp, bp}}
def sh(*a, t=40):
    try: r = subprocess.run(a, capture_output=True, text=True, timeout=t); return r.returncode, r.stdout + r.stderr
    except (subprocess.TimeoutExpired, OSError) as e: return 99, type(e).__name__
def load(p, d=None):
    try: return json.load(open(p))
    except (OSError, ValueError): return {} if d is None else d
def save(p, x, uid=0, gid=0, mode=0o600):
    with open(p + '.tmp', 'w') as f: json.dump(x, f, indent=1)
    os.chown(p + '.tmp', uid, gid); os.chmod(p + '.tmp', mode); os.replace(p + '.tmp', p)
def show(unit): return dict(l.split('=', 1) for l in sh('systemctl', 'show', unit, '-p', 'ActiveState,Result,InactiveEnterTimestampMonotonic,ActiveEnterTimestampMonotonic,UnitFileState')[1].splitlines() if '=' in l)
UP = float(open('/proc/uptime').read().split()[0])
st = load(V + 'health-state.json'); strikes = st.setdefault('strikes', {}); fixes = st.setdefault('fixes', {}); slow = st.setdefault('slow', {})
def every(name, hours, fn):
    """Run a heavier test only every few hours; repeat it each time while it fails."""
    o = slow.get(name)
    if DRY or not o or not o['ok'] or NOW - o['t'] > hours * 3600: ok, why = fn(); slow[name] = {'t': NOW, 'ok': ok, 'why': why}
    return slow[name]['ok'], slow[name]['why']
def restart(unit):
    """At most 2 restarts of a unit in 3 hours, so a repair can never loop."""
    h = [t for t in fixes.get(unit, []) if NOW - t < 10800]
    if len(h) >= 2: return False
    if not DRY: fixes[unit] = h + [NOW]; sh('systemctl', 'restart', '--no-block', unit); print('restarted', unit, flush=True)
    return True
def http(url, body=None, hd=None, t=45):
    with u.urlopen(u.Request(url, None if body is None else json.dumps(body).encode(), {'Content-Type': 'application/json', **(hd or {})}), timeout=t) as f: return f.read()
def run(usr, L):
    H = f'/home/{usr}/'; out = []; pw = pwd.getpwnam(usr)
    def check(name, ok, why='', fix=None, patience=3, alert_after=1):
        """patience: failures in a row before a restart. alert_after: failures in a row before it counts as a problem."""
        k = f'{usr}:{name}'; n = strikes[k] = 0 if ok else strikes.get(k, 0) + 1; did = ''
        if not ok and fix and n >= patience and n % patience == 0:
            did = 'restarted, watching' if all([restart(x) for x in fix]) else 'restarting did not help'
        bad = not ok and (did == 'restarting did not help' or n > (patience if fix else alert_after - 1))
        out.append({'check': name, 'ok': ok, 'detail': why if not ok else '', 'action': did, 'needs_attention': bad})
    try: http(f"http://127.0.0.1:{L['zp']}/connector/ping", t=20); http(f"http://127.0.0.1:{L['zp']}/api/users/0/items?limit=1"); ok, why = True, ''
    except Exception as e: ok, why = False, f'no answer ({type(e).__name__})'
    check('Zotero', ok, why, [L['z']])
    try:
        tok = open(H + 'Zotero/zocrates-data/backend.auth').read().strip()
        r = json.loads(http(f"http://127.0.0.1:{L['bp']}/mcp/search", {'query': 'research methods', 'limit': 2}, {'Authorization': 'Bearer ' + tok}, 90)); ok = bool(r.get('results')); why = '' if ok else 'search found nothing'
    except Exception as e: ok, why = False, f'no answer ({type(e).__name__})'
    s = show(L['up']); p = load(H + 'tools/progress.json'); age = NOW - p.get('t', NOW)
    # adding a very long book to the index keeps search busy for a while; that is not a freeze, so wait up to 2 hours
    busy = s.get('ActiveState') == 'activating' and age < 7200
    check('Search', ok, why + (', probably busy adding a long document' if busy and not ok else ''), [L['b']], patience=12 if busy else 3)
    if s.get('ActiveState') == 'activating': ok = age < 15600; why = f'one file has been converting for {age/3600:.1f} hours'; fix = [L['b'], L['up']]
    else:
        idle = UP - int(s.get('InactiveEnterTimestampMonotonic') or 0) / 1e6; ok = idle < 1800; why = f'no update for {idle/60:.0f} minutes'; fix = [L['up'] + '.timer']
        if ok and s.get('Result') != 'success': ok, why, fix = False, 'the last update failed', None
    check('Updates', ok, why, fix, patience=1 if fix else 3, alert_after=3)
    f = p.get('drive_failing_since'); check('Google Drive copy', not f or NOW - f < 3600, f'failing for {(NOW-(f or NOW))/3600:.1f} hours')
    def drive(): r = sh('runuser', '-u', usr, '--', H + 'apps/bin/rclone', '--config', H + '.config/rclone/rclone.conf', 'about', 'gdrive:', '--json', '--retries', '1', '--contimeout', '15s'); return r[0] == 0, '' if r[0] == 0 else 'Google Drive refused or did not answer; it may need a new sign-in'
    check('Google Drive sign-in', *every(usr + ':drive', 3, drive), alert_after=2)
    try:
        with tempfile.TemporaryDirectory() as td:  # a copy with its -wal file, so the newest state is counted
            for x in ('', '-wal'):
                if os.path.exists(H + 'Zotero/zotero.sqlite' + x): shutil.copy(H + 'Zotero/zotero.sqlite' + x, td + '/z' + x)
            c = sqlite3.connect(td + '/z'); n = c.execute('select count(*) from items where synced=0').fetchone()[0]; c.close()
        since = slow.pop(usr + ':unsynced', None) if not n else slow.setdefault(usr + ':unsynced', {'t': NOW}); ok = not n or NOW - since['t'] < 7200
        check('Zotero sync', ok, f'{n} changes have not reached zotero.org for over 2 hours; Zotero may need a new sign-in')
    except (sqlite3.Error, OSError): pass  # caught mid-write; tried again next time
    check('Claude chat', show(L['c']).get('ActiveState') == 'active', 'not running', [L['c']], patience=1)
    a = load(H + '.claude/.credentials.json').get('claudeAiOauth', {}); left = ((a.get('refreshTokenExpiresAt') or 0) / 1000 - NOW) / 86400
    check('Claude sign-in', bool(a) and (left > 5 or not a.get('refreshTokenExpiresAt')), f'ends in {left:.0f} days' if left > 0 else 'has ended')
    agy = sh('runuser', '-u', usr, '--', 'env', f'XDG_RUNTIME_DIR=/run/user/{pw.pw_uid}', 'systemctl', '--user', 'is-active', 'antigravity-cli-daemon')[1].strip()
    if os.path.exists(H + '.config/systemd/user/antigravity-cli-daemon.service'): check('agy', agy == 'active', 'not running', alert_after=3)
    b = load(H + 'tools/backup.json').get('t', 0); check('Backup', NOW - b < 50 * 3600, 'no backup in 2 days' if b else 'no backup yet')
    st_ = load(H + 'tools/state.json'); given = [k for k, v in st_.get('fails', {}).items() if v >= 3]
    save(V + f'health-{usr}.json', {'time': NOW, 'checked': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(NOW)), 'all_ok': all(x['ok'] for x in out), 'checks': out,
        'converting_now': s.get('ActiveState') == 'activating' and p.get('doing') or None, 'files_that_could_not_be_converted': given, 'claude_sign_in_days_left': round(left) if left > 0 else None}, 0, pw.pw_gid, 0o640)
    return [f"Library {L['n']}: {x['check']}: {x['detail']}" + (f" ({x['action']})" if x['action'] else '') for x in out if x['needs_attention']]
bad = []
for usr, L in LIBS.items():
    try: bad += run(usr, L)
    except Exception as e: bad.append(f"Library {L['n']}: health check error {type(e).__name__}: {e}")
d = shutil.disk_usage('/')
if d.free < 20e9: bad.append(f'Server: only {d.free/1e9:.0f} GB of disk left')
m = {l.split(':')[0]: int(l.split()[1]) // 1024 for l in open('/proc/meminfo')}
low = m['MemAvailable'] < 700; strikes['mem'] = strikes.get('mem', 0) + 1 if low else 0
if strikes['mem'] >= 3: bad.append(f"Server: memory has been low for {strikes['mem']*10} minutes ({m['MemAvailable']} MB free)")
if not DRY: save(V + 'health-state.json', st)
print('PROBLEMS:' if bad else 'ALL OK', *bad, sep='\n' if bad else ' ')
try: url = open('/etc/paper-library/ping-url').read().strip()
except OSError: url = ''
if url and not DRY:
    try: u.urlopen(u.Request(url + ('/fail' if bad else ''), '\n'.join(bad or ['all ok']).encode()), timeout=20)
    except Exception as e: print('ping failed:', type(e).__name__)

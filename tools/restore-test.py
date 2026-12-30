"""Try a restore: newest backup from Drive into a scratch folder, compare with the live files. Usage: restore-test.py"""
import json, os, sqlite3, subprocess, tempfile, hashlib
H=os.path.expanduser('~')+'/'; R=H+'apps/bin/rclone'; f=json.load(open(H+'tools/drive_folders.json'))["Zotero Backup (don't touch)"]; b=json.load(open(H+'tools/backup.json'))
with tempfile.TemporaryDirectory(dir=H) as t:
    subprocess.run([R,'--drive-root-folder-id',f,'copyto','gdrive:'+b['file'],t+'/b.zst'],check=True); os.mkdir(t+'/r'); subprocess.run(['tar','-C',t+'/r','-I','zstd','-xf',t+'/b.zst'],check=True)
    n=0; same=0; diff=[]; secret=[]
    for r,_,fs in os.walk(t+'/r'):
        for x in fs:
            p=f'{r}/{x}'; rel=os.path.relpath(p,t+'/r'); n+=1
            if x in('zotero_key.json','webdav-pass','openalex.env','backend.auth','xauth') or 'rclone.conf' in x: secret.append(rel)
            live=('/' if rel.startswith('var/') else H)+rel
            if os.path.exists(live) and hashlib.md5(open(live,'rb').read()).digest()==hashlib.md5(open(p,'rb').read()).digest(): same+=1
            elif not x.endswith(('.db','.sqlite3','.sqlite')): diff.append(rel)
    z=sqlite3.connect(t+'/r/Zotero/zotero.sqlite'); live=sqlite3.connect(f'file:{H}Zotero/zotero.sqlite?mode=ro&immutable=1',uri=True); q='select count(*) from items'
    print('files',n,'identical',same,'changed since',len(diff),diff[:6],'| keys inside:',secret or 'none','| library items',z.execute(q).fetchone()[0],'live',live.execute(q).fetchone()[0],'| papers',len(os.listdir(t+'/r/Zotero/zocrates-data/corpus')),'live',len(os.listdir(H+'Zotero/zocrates-data/corpus')))

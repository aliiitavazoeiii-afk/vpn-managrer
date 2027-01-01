from pathlib import Path
import base64,gzip,hashlib,os,json,re,subprocess,secrets,sys,tempfile
from provision import installer,hosts
from collections import Counter

def build(work,names,out):
    os.umask(0o077)
    data=next(l[9:] for l in (work/'data').read_text().splitlines() if l.startswith('NPV_DATA='))
    mapping,ids=json.loads(data)
    if len(set(ids))!=383 or len(ids)!=383 or not all(type(i)==int and i>0 for i in ids):raise ValueError('unexpected snapshot')
    if Counter(mapping[str(i)] for i in ids)!=dict(zip(hosts,[64]*5+[63])):raise ValueError('unexpected distribution')
    if out.exists():
        if (out/'snapshot').read_text()!=data:raise ValueError('snapshot changed')
        print('REUSING_SAVED_COMMANDS');return
    stage=Path(tempfile.mkdtemp(dir=out.parent,prefix='maya-building-'))
    (stage/'snapshot').write_text(data)
    password=secrets.token_urlsafe(18)
    (stage/'link').write_text('https://usersmanager.ir/my-file/start#'+password+'\n')
    (stage/'check').write_text(hashlib.sha256(password.encode()).hexdigest())
    digest=subprocess.check_output(['openssl','passwd','-6','-stdin'],input=password+'\n',text=True).strip()
    if not re.fullmatch(r'\$6\$[a-zA-Z0-9./]+\$[a-zA-Z0-9./]+',digest):raise ValueError('hash failure')
    names={str(i):str(n or '') for i,n in names}
    tab=str.maketrans(dict(zip('ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیآكئي','abptjjchxdzrzjsssdttagfqkglmnovyakyi')))
    users={}
    for i in ids:
        if str(i) not in names:raise ValueError('missing subscription')
        slug=re.sub('[^a-z]+','',names[str(i)].lower().translate(tab))[:17] or 'maya'
        users[i]=slug+'_'+str(i)
    (stage/'users.json').write_text(json.dumps(users))
    template=installer[:installer.index('ip4=$(')]+'echo "INSTALLING $host"\n'+installer[installer.index('test -x /usr/sbin/nologin'):]
    template=template.replace('^maya[0-9]+$', '^[a-z]+_[0-9]+$')
    for h in hosts:
        group=h.split('.')[0]
        members=[users[i] for i in ids if mapping[str(i)]==h]
        script=template.replace('__HOST__',h).replace('__BATCH__',secrets.token_hex(16)).replace('__LIST__','\n'.join(u+':'+digest for u in members))
        subprocess.run(['bash','-n'],input=script,text=True,check=True)
        payload=base64.b64encode(gzip.compress(script.encode(),9)).decode()
        sha=hashlib.sha256(script.encode()).hexdigest()
        cmd='(set -euo pipefail; umask 077; t=$(mktemp); trap \'rm -f "$t"\' EXIT; echo '+payload+' | base64 -d | gzip -dc > "$t"; echo "'+sha+'  $t" | sha256sum -c -; bash "$t")'
        (stage/group).write_text(cmd+'\n')
        print(group,len(members))
    stage.rename(out)

if __name__=='__main__':
    names=json.loads(next(l[6:] for l in sys.stdin if l.startswith('NAMES=')))
    build(Path(sys.argv[1]),names,Path(sys.argv[2]))

import re
from pathlib import Path

def add(text):
    if '/srv/provider-v2' in text:
        raise ValueError('EXISTING_MOUNT')
    result=[]
    seen=[]
    service=None
    for line in text.splitlines(True):
        m=re.match(r'^  ([a-zA-Z0-9_-]+):\s*$',line)
        if m: service=m[1]
        elif line.strip() and not line.startswith((' ','#')): service=None
        result.append(line)
        if service in ('app','sms-gateway') and line.strip()=='volumes:' and line.startswith('    volumes:'):
            seen.append(service)
            result.append('      - /var/lib/hesab-provider-export-v3:/srv/provider-v2:ro\n')
    if sorted(seen)!=['app','sms-gateway']: raise ValueError('UNSUPPORTED_COMPOSE')
    return ''.join(result)

if __name__=='__main__':
    path=Path('docker-compose.sms.yml')
    if path.is_symlink(): raise ValueError('SYMLINK')
    path.write_text(add(path.read_text()))

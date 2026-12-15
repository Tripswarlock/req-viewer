"""Small, bounded DER reader for displaying PKCS #10. No signature validation."""
import base64
import ipaddress
from pathlib import Path

FIELDS=[line.split('\t') for line in Path(__file__).with_name('labels.tsv').read_text(encoding='utf-8').splitlines()]
LABELS={line[0]:line[1] for line in FIELDS}
SHORT={line[0]:line[2] for line in FIELDS if len(line)>2}
ORDER={k:i for i,k in enumerate(LABELS)}
USAGES=['Цифровая подпись','Неотказуемость','Шифрование ключей','Шифрование данных','Согласование ключей','Подпись сертификатов','Подпись списков отзыва','Только шифрование','Только расшифрование']
LIMIT=4*1024*1024

def require(condition):
    if not condition:
        raise ValueError('Некорректная структура запроса')

class Node:
    def __init__(self,t,v,header=b''):
        self.tag=t
        self.v=v
        self.header=header

    def children(self,tag=48):
        require(self.tag==tag)
        pos=0
        out=[]
        b=self.v
        while pos<len(b):
            require(len(out)<1024 and pos+2<=len(b))
            start=pos
            t,n=b[pos:pos+2]
            pos+=2
            if n>=128:
                size=n-128
                require(1<=size<=4 and pos+size<=len(b))
                n=int.from_bytes(b[pos:pos+size],'big')
                pos+=size
                require(n>=128)
            require(n<=len(b)-pos)
            out.append(Node(t,b[pos:pos+n],b[start:pos]))
            pos+=n
        return out

    def oid(self):
        require(self.tag==6 and 0<len(self.v)<=128 and self.v[-1]<128)
        nums=[]
        x=0
        for c in self.v:
            x=x*128+(c&127)
            require(x<2**62)
            if c<128:
                if not nums:
                    first=min(x//40,2)
                    nums.append(first)
                    x-=first*40
                nums.append(x)
                x=0
        return '.'.join(map(str,nums))

    def text(self):
        enc={12:'utf8',18:'ascii',19:'ascii',20:'cp1251',22:'ascii',26:'ascii',28:'utf-32-be',30:'utf-16-be'}.get(self.tag)
        if not enc:
            return self.v.hex().upper()
        return ''.join(c if c>=' ' and not '\u202a'<=c<='\u202e' else ' ' for c in self.v.decode(enc,errors='replace'))

def single(b):
    node,=Node(48,b).children()
    return node

def label(k):
    return LABELS.get(k,k)

def alt_name(n):
    if n.tag==135:
        return str(ipaddress.ip_address(n.v))
    return Node(22,n.v).text() if n.tag in (129,130,134) else n.v.hex().upper()

def extension(k,v):
    if k=='2.5.29.15':
        return ', '.join(s for i,s in enumerate(USAGES) if 1+i//8<len(v.v) and v.v[1+i//8] & (128>>(i%8)))
    if k=='2.5.29.37':
        return ', '.join(label(n.oid()) for n in v.children())
    if k=='2.5.29.32':
        return ', '.join(n.children()[0].oid() for n in v.children())
    if k=='2.5.29.17':
        return ', '.join(alt_name(n) for n in v.children())
    if k=='2.5.29.16':
        values=[]
        for n in v.children():
            s=n.v.decode('ascii')
            if len(s)==15 and s.endswith('Z') and s[:-1].isdigit():
                s=f'{s[6:8]}.{s[4:6]}.{s[:4]} {s[8:10]}:{s[10:12]}:{s[12:14]} UTC'
            values.append(('с ' if n.tag==128 else 'по ')+s)
        return ', '.join(values)
    return v.text()

def hex_bytes(value):
    return value.hex(' ').upper()

def subject_label(k,technical=False):
    code=SHORT.get(k,'OID.'+k)
    if k not in LABELS:
        return code
    return code+' · '+LABELS[k] if technical else LABELS[k]+' ('+code+')'

def extension_rows(k,node,value):
    if k=='2.5.29.17':
        names={129:'E-mail',130:'DNS',134:'URI',135:'IP'}
        return [('SAN · '+names.get(n.tag,'Имя'),alt_name(n)) for n in node.children()]
    if k=='2.5.29.37':
        return [('EKU · '+label(n.oid()),n.oid()) for n in node.children()]
    if k in ('2.5.29.15','2.5.29.32','2.5.29.16'):
        return [(label(k),item) for item in value.split(', ') if item]
    return [(label(k),value)] if k in LABELS else []

def parse(der,fmt):
    info,signature,bits=single(der).children()
    parts=info.children()
    require(len(parts) in (3,4) and parts[0].tag==2 and parts[0].v==b'\0' and bits.tag==3 and len(bits.v)>1)
    key,keybits=parts[2].children()
    require(keybits.tag==3 and len(keybits.v)>1 and keybits.v[0]<8)
    owner=[]
    for group in parts[1].children():
        for pair in group.children(49):
            oid,value=pair.children()
            owner.append((oid.oid(),value.text()))
            require(len(owner)<=150)
    subject=', '.join(k+'='+v for k,v in owner)
    separate=sorted([(subject_label(k,technical=True),v) for k,v in owner],key=lambda item:item[0].split(' ')[0])
    owner.sort(key=lambda x:ORDER.get(x[0],999))
    alg=key.children()
    key_oid=alg[0].oid()
    sig_oid=signature.children()[0].oid()
    technical=[('Алгоритм ключа',label(key_oid)),('Алгоритм подписи',label(sig_oid))]
    details=[('Формат','PKCS #10  ·  '+fmt),('Версия запроса','V1'),('Subject',subject or 'Не указан'),
             *separate,
             ('OID алгоритма ключа',key_oid),('OID алгоритма подписи',sig_oid),
             ('Длина поля ключа',str((len(keybits.v)-1)*8-keybits.v[0])+' бит (BIT STRING)'),
             ('Параметры ключа (HEX)',hex_bytes(alg[1].header+alg[1].v) if len(alg)>1 else 'Отсутствуют')]
    if len(parts)==4:
        for attr in parts[3].children(160):
            name,values=attr.children()
            if name.oid()!='1.2.840.113549.1.9.14':
                continue
            details.append(('OID запроса расширений',name.oid()))
            for ext in values.children(49)[0].children():
                fields=ext.children()
                k=fields[0].oid()
                data=fields[-1].v
                try:
                    node=single(data)
                    value=extension(k,node)
                    details.extend(extension_rows(k,node,value))
                except (ValueError,IndexError):
                    value=data.hex().upper()
                technical.append((label(k),value))
                title=label(k)+' · '+k if k in LABELS else k
                details.append((title+' (HEX)',hex_bytes(data)))
                require(len(technical)<=100 and len(details)<=1024)
    details.append(('Открытый ключ (HEX)',hex_bytes(keybits.v[1:])))
    groups=[]
    if owner:
        groups.append(('Владелец',[(subject_label(k),v) for k,v in owner]))
    groups.append(('Запрос и расширения',technical))
    require(sum(len(k)+len(v) for k,v in details)<524288)
    return groups,details

def read(path):
    with open(path,'rb') as f:
        b=f.read(LIMIT+1)
    if not b:
        raise ValueError('Файл пуст.')
    if len(b)>LIMIT:
        raise ValueError('Размер файла превышает 4 МБ.')
    if b.startswith((b'\xff\xfe',b'\xfe\xff')):
        raw=b.decode('utf-16',errors='replace')
    elif b[:1]==b'0' and len(b)>1 and b[1]>=128 or b'\0' in b:
        raw=None
    else:
        try:
            raw=b.decode('utf-8-sig')
        except UnicodeError:
            raw=b.decode('cp1251',errors='replace')
    fmt='DER → Base64' if raw is None else 'Base64'
    try:
        if raw is None:
            der=b
        else:
            body=raw.strip()
            for header in ['CERTIFICATE REQUEST','NEW CERTIFICATE REQUEST']:
                begin,end='-----BEGIN '+header+'-----','-----END '+header+'-----'
                if body.startswith(begin) and body.endswith(end):
                    fmt='PEM'
                    body=body[len(begin):-len(end)]
                    break
            der=base64.b64decode(''.join(body.split()),validate=True)
        groups,details=parse(der,fmt)
        require(sum(len(k)+len(v) for title,rows in groups for k,v in rows)<131072)
        txt='\n\n'.join(title+'\n'+'\n'.join(k+': '+v for k,v in rows) for title,rows in groups)
        return groups,txt,raw if raw is not None else base64.encodebytes(b).decode('ascii'),'PKCS #10  ·  '+fmt,details
    except (ValueError,IndexError):
        if raw is None:
            raise ValueError('Не удалось распознать двоичный запрос PKCS #10.')
        return [],'',raw,'Текстовый файл  ·  поля PKCS #10 не распознаны',[]

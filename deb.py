"""Build with python3 deb.py [output directory] and dpkg-deb."""
from pathlib import Path
from datetime import date
import tempfile,subprocess,sys,hashlib,os
src=Path(__file__).resolve().parent
out=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
out.mkdir(parents=True,exist_ok=True)
deb=out/'req-viewer_1.0.1-1_all.deb'
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'req-viewer'
    os.umask(0o022)
    def put(path,data,mode=0o644):
        p=root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data if isinstance(data,bytes) else data.encode())
        p.chmod(mode)
    put('usr/share/req-viewer/build-date.txt',date.today().strftime('%d.%m.%Y'))
    for name in ['reader.py','viewer.py','updates.py','labels.tsv','icon.png']:
        put('usr/share/req-viewer/'+name,(src/name).read_bytes())
    put('usr/share/doc/req-viewer/copyright', (src/'LICENSE').read_bytes())
    put('usr/bin/req-viewer','''#!/bin/sh
exec /usr/bin/python3 -B -s /usr/share/req-viewer/viewer.py "$@"
''',0o755)
    put('usr/share/icons/hicolor/256x256/apps/req-viewer.png',(src/'icon.png').read_bytes())
    put('usr/share/applications/req-viewer.desktop','''[Desktop Entry]
Type=Application
Name=REQ Viewer
GenericName=Certificate request viewer
GenericName[ru]=Просмотр запросов на сертификат
Comment=View and copy PKCS #10 request fields
Comment[ru]=Просмотр и копирование полей запроса PKCS #10
Exec=req-viewer %f
Terminal=false
Icon=req-viewer
Categories=Utility;
MimeType=application/pkcs10;application/x-pkcs10;
Keywords=REQ;CSR;PKCS10;
''')
    put('usr/share/mime/packages/req-viewer.xml','''<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/pkcs10">
    <comment>PKCS #10 certificate request</comment>
    <comment xml:lang="ru">Запрос на сертификат PKCS #10</comment>
    <glob pattern="*.req" weight="80"/>
    <glob pattern="*.csr" weight="80"/>
    <glob pattern="*.p10"/>
  </mime-type>
</mime-info>
''')
    put('DEBIAN/control','''Package: req-viewer
Version: 1.0.1-1
Section: utils
Priority: optional
Architecture: all
Maintainer: Петровский Дмитрий <Tripswarlock@users.noreply.github.com>
Homepage: https://github.com/Tripswarlock/req-viewer
Depends: python3 (>= 3.8), python3-pyqt5 (>= 5.12), shared-mime-info, desktop-file-utils
Description: Local viewer for PKCS 10 certificate requests
 Read REQ, CSR and P10 files, inspect subject fields and copy plain text.
 Russian user interface for the Fly desktop and other Qt environments.
''')
    put('DEBIAN/md5sums',''.join(hashlib.md5(p.read_bytes()).hexdigest()+'  '+p.relative_to(root).as_posix()+'\n' for p in sorted((root/'usr').rglob('*')) if p.is_file()))
    subprocess.run(['dpkg-deb','--root-owner-group','-Zxz','--build',str(root),str(deb)],check=True)

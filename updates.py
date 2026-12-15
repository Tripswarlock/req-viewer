# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import json
from pathlib import Path
import re
import tempfile
import threading
import urllib.request
from PyQt5.QtCore import QObject, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices

VERSION='1.0.1'
REPO='Tripswarlock/req-viewer'
LATEST='https://api.github.com/repos/'+REPO+'/releases/latest'

def fetch(url,limit):
    req=urllib.request.Request(url,headers={'User-Agent':'REQ-Viewer'})
    with urllib.request.urlopen(req,timeout=20) as response:
        if not response.url.startswith('https://'):
            raise ValueError('HTTPS required')
        data=response.read(limit+1)
        if len(data)>limit:
            raise ValueError('Too large')
        return data

def parse(data,current=VERSION):
    release=json.loads(data)
    tag=release['tag_name']
    if release['draft'] or release['prerelease'] or not re.fullmatch(r'v[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}',tag):
        raise ValueError('Bad release')
    version=tag[1:]
    if tuple(map(int,version.split('.')))<=tuple(map(int,current.split('.'))):
        return None
    for a in release['assets']:
        filename=a['name']
        if not re.fullmatch('req-viewer_'+re.escape(version)+r'-[0-9]{1,5}_all\.deb',filename):
            continue
        url=f'https://github.com/{REPO}/releases/download/{tag}/{filename}'
        if a['browser_download_url']!=url or not 0<a['size']<=33554432 or not re.fullmatch('sha256:[0-9a-f]{64}',a['digest']):
            raise ValueError('Bad metadata')
        return dict(a,version=version)
    raise ValueError('No matching DEB')

def check():
    return parse(fetch(LATEST,1048576))

def verify(data,asset):
    if len(data)!=asset['size'] or 'sha256:'+hashlib.sha256(data).hexdigest()!=asset['digest']:
        raise ValueError('Invalid package')

def download(asset):
    data=fetch(asset['browser_download_url'],asset['size'])
    verify(data,asset)
    cache=Path.home()/'.cache'/'req-viewer'
    cache.mkdir(mode=0o700,parents=True,exist_ok=True)
    file=Path(tempfile.mkdtemp(dir=cache))/asset['name']
    with file.open('xb') as f:
        f.write(data)
    return file

class UpdateControl(QObject):
    finished=pyqtSignal(object,bool)

    def __init__(self,dialog,button,status):
        super().__init__(dialog)
        self.dialog=dialog
        self.button=button
        self.status=status
        self.asset=None
        self.button.clicked.connect(self.start)
        self.finished.connect(self.done)
        dialog.finished.connect(self.cancel)

    def cancel(self,*args):
        self.dialog=None

    def start(self):
        self.button.setEnabled(False)
        self.status.setText('Загрузка и проверка пакета…' if self.asset else 'Проверка релизов GitHub…')
        threading.Thread(target=self.worker,daemon=True).start()

    def worker(self):
        try:
            result=download(self.asset) if self.asset else check()
            ok=True
        except Exception:
            result,ok=None,False
        try:
            self.finished.emit(result,ok)
        except RuntimeError:
            pass  # The dialog was destroyed.

    def done(self,result,ok):
        if not self.dialog or not self.dialog.isVisible():
            return
        self.button.setEnabled(True)
        if not ok:
            self.status.setText('Не удалось проверить пакет.' if self.asset else 'Не удалось проверить обновления.')
            self.asset=None
            self.button.setText('Проверить обновления')
        elif self.asset:
            if QDesktopServices.openUrl(QUrl.fromLocalFile(str(result))):
                self.status.setText('Завершите установку и перезапустите программу.')
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(result.parent)))
                self.status.setText('Откройте скачанный DEB для установки.')
        elif result:
            self.asset=result
            self.status.setText('Доступна новая версия.')
            self.button.setText('Обновить до '+result['version'])
        else:
            self.status.setText('Установлена актуальная версия.')

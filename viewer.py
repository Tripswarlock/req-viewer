#!/usr/bin/python3
import sys
from pathlib import Path
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QKeySequence, QTextOption
from PyQt5.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QVBoxLayout,QFrame,
    QPushButton,QShortcut,QScrollArea,QStackedWidget,QPlainTextEdit,QFileDialog,QMessageBox,QSizePolicy,QDialog)
from reader import read
from updates import UpdateControl,VERSION

STYLE="""
QWidget {font-size:14px; color:#1D2431}
QWidget#main, QScrollArea {background:#f4f5f8; border:none}
QLabel#name {font-size:21px; font-weight:600}
QLabel#secondary {color:#626e80; font-size:13px}
QLabel#group {font-weight:600; color:#546175; padding:0 0 4px 4px}
QLabel#key {color:#5a6679}
QLabel#value {font-size:15px; color:#192333; selection-background-color:#b4d7ff; selection-color:#102337}
QPushButton {border:none; border-radius:9px; color:#1469d2; background:white; padding:9px 16px; font-weight:600}
QPushButton:hover {background:#e5eefe}
QPushButton:focus {color:#07428e; text-decoration:underline}
QPushButton#primary {background:#106fe4; color:white}
QPushButton#primary:hover {background:#065bcc}
QPushButton#segment {color:#566377; background:transparent; padding:6px 16px}
QPushButton#segment:checked {background:white; color:#1d2431}
QPushButton#segment:disabled {color:#939ba9}
QPushButton#copy {padding:4px; border-radius:7px}
QPushButton#copy:focus {background:#e5eefe}
QFrame#card,QPlainTextEdit {border:none; border-radius:15px; background:white}
QPlainTextEdit {font-size:15px; padding:17px; selection-background-color:#b4d7ff; selection-color:#102337}
QFrame#segments {background:#e3e6eb; border-radius:11px}
QFrame#rule {background:#eaecf0}
QScrollBar:vertical {width:11px;background:transparent}
QScrollBar::handle:vertical {border-radius:4px; background:#b9c3cf; min-height:24px; margin:1px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
"""

def layout(widget,kind=QVBoxLayout,space=0,padding=(0,0,0,0)):
    box=kind(widget)
    box.setContentsMargins(*padding)
    box.setSpacing(space)
    return box

def label(text,name=''):
    w=QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(text)
    w.setObjectName(name)
    return w

def frame(name):
    w=QFrame()
    w.setObjectName(name)
    return w

def button(text,action,name=''):
    b=QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setObjectName(name)
    b.clicked.connect(action)
    return b

def copy_icon():
    pix=QPixmap(44,44)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor('#1775e6'),3))
    p.setBrush(Qt.white)
    for i in [4,14]:
        p.drawRoundedRect(i,i-1,24,28,5,5)
    p.end()
    return QIcon(pix)

class Viewer(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName('main')
        self.setWindowTitle('REQ Viewer')
        logo=QPixmap(str(Path(__file__).with_name('icon.png')))
        self.setWindowIcon(QIcon(logo))
        self.setMinimumSize(620,460)
        size=QApplication.primaryScreen().availableGeometry()
        self.resize(min(836,size.width()-30),min(707,size.height()-60))
        self.setAcceptDrops(True)
        self.doc=None
        self.mode=0
        self.icon=copy_icon()
        base=layout(self,padding=(24,22,24,16),space=17)
        header=QHBoxLayout()
        header.setSpacing(13)
        mark=label('')
        mark.setPixmap(logo.scaled(50,50,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        header.addWidget(mark)
        title=QVBoxLayout()
        self.name=label('REQ Viewer','name')
        self.fmt=label('Просмотр запросов на сертификат','secondary')
        self.fmt.setWordWrap(True)
        self.name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        title.setSpacing(3)
        title.addWidget(self.name)
        title.addWidget(self.fmt)
        header.addLayout(title,1)
        self.about_btn=button('О программе',self.about)
        self.about_btn.setStyleSheet('background:transparent; padding:8px')
        header.addWidget(self.about_btn)
        header.addWidget(button('Открыть…',self.choose))
        base.addLayout(header)
        self.toolbar=QWidget()
        bar=layout(self.toolbar,QHBoxLayout)
        tabs=frame('segments')
        group=layout(tabs,QHBoxLayout,padding=(3,3,3,3))
        self.tabs=[]
        for i,text in enumerate(['Поля','Текст','Исходник']):
            b=button(text,lambda _,i=i:self.switch(i),'segment')
            b.setCheckable(True)
            b.setFixedWidth(113)
            group.addWidget(b)
            self.tabs.append(b)
        bar.addWidget(tabs)
        bar.addStretch()
        self.allbtn=button('Копировать всё',self.copy_all,'primary')
        self.allbtn.setToolTip('Весь текст текущей вкладки (Ctrl+Shift+C)')
        bar.addWidget(self.allbtn)
        base.addWidget(self.toolbar)
        self.toolbar.hide()
        self.stack=QStackedWidget()
        base.addWidget(self.stack,1)
        empty=frame('card')
        box=layout(empty,space=14)
        box.addStretch()
        big=label('')
        big.setPixmap(logo.scaled(96,96,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        for w in [big,label('Перетащите файл сюда','name'),label('REQ, CSR или P10  ·  до 4 МБ','secondary'),button('Выбрать файл…',self.choose,'primary')]:
            box.addWidget(w,0,Qt.AlignHCenter)
        box.addStretch()
        self.stack.addWidget(empty)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.stack.addWidget(self.scroll)
        self.body=QPlainTextEdit()
        self.body.setReadOnly(True)
        self.body.setAcceptDrops(False)
        self.body.setWordWrapMode(QTextOption.WrapAnywhere)
        self.stack.addWidget(self.body)
        self.status=label('Ctrl+O   Открыть файл','secondary')
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        base.addWidget(self.status)
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hint)
        self.setStyleSheet(STYLE)
        QShortcut(QKeySequence.Open,self,activated=self.choose)
        QShortcut(QKeySequence('Ctrl+Shift+C'),self,activated=self.copy_all)
        QShortcut(QKeySequence.SelectAll,self,activated=self.select_all)

    def about(self):
        dlg=QDialog(self)
        dlg.setWindowTitle('О программе')
        dlg.setObjectName('main')
        box=layout(dlg,space=7,padding=(28,24,28,22))
        mark=label('')
        mark.setPixmap(self.windowIcon().pixmap(76,76))
        for w in [mark,label('REQ Viewer','name'),label('Версия '+VERSION,'secondary')]:
            box.addWidget(w,0,Qt.AlignHCenter)
        box.addSpacing(9)
        card=frame('card')
        fields=layout(card,space=10,padding=(18,16,18,16))
        date_file=Path(__file__).with_name('build-date.txt')
        date=date_file.read_text(encoding='ascii').strip() if date_file.exists() else 'Из исходников'
        for key,value in [('Автор','Петровский Дмитрий'),('Дата сборки',date)]:
            row=QHBoxLayout()
            row.addWidget(label(key,'key'))
            row.addStretch()
            row.addWidget(label(value))
            fields.addLayout(row)
        row=QHBoxLayout()
        row.addWidget(label('Лицензия','key'))
        row.addStretch()
        license_link=QLabel('<a href="license" style="color:#1069d8">GNU GPL v3</a>')
        license_link.linkActivated.connect(self.license_text)
        row.addWidget(license_link)
        fields.addLayout(row)
        box.addWidget(card)
        box.addSpacing(8)
        link=QLabel('<a style="color:#1069d8" href="https://github.com/Tripswarlock/req-viewer">github.com/Tripswarlock/req-viewer</a>')
        link.setOpenExternalLinks(True)
        link.setTextInteractionFlags(Qt.TextBrowserInteraction)
        box.addWidget(link,0,Qt.AlignHCenter)
        box.addSpacing(12)
        status=label('Проверка по запросу через GitHub','secondary')
        status.setAlignment(Qt.AlignCenter)
        status.setFixedWidth(360)
        status.setWordWrap(True)
        status.setFixedHeight(34)
        box.addWidget(status,0,Qt.AlignHCenter)
        actions=QHBoxLayout()
        check=QPushButton('Проверить обновления')
        check.setObjectName('primary')
        check.setCursor(Qt.PointingHandCursor)
        check.setAutoDefault(False)
        dlg.updates=UpdateControl(dlg,check,status)
        actions.addWidget(check)
        actions.addWidget(button('Закрыть',dlg.accept))
        box.addLayout(actions)
        dlg.setFixedSize(max(410,dlg.sizeHint().width()),dlg.sizeHint().height())
        dlg.exec_()
        dlg.deleteLater()

    def license_text(self):
        dlg=QDialog(self)
        dlg.setWindowTitle('GNU GPL v3')
        box=layout(dlg)
        terms=QPlainTextEdit()
        terms.setReadOnly(True)
        source=Path(__file__).with_name('LICENSE')
        if not source.exists():
            source=Path(__file__).resolve().parent.parent/'doc/req-viewer/copyright'
        try:
            terms.setPlainText(source.read_text(encoding='utf-8'))
        except OSError:
            terms.setPlainText('GNU GPL v3 — https://www.gnu.org/licenses/gpl-3.0.html')
        box.addWidget(terms)
        dlg.resize(700,520)
        dlg.exec_()
        dlg.deleteLater()

    def select_all(self):
        if self.doc:
            if self.mode==0:
                self.switch(1)
            self.body.setFocus()
            self.body.selectAll()

    def hint(self):
        self.timer.stop()
        self.status.setStyleSheet('')
        self.status.setText('Значок справа копирует значение.   Ctrl+C — выделенный фрагмент.' if self.mode==0 else 'Ctrl+A — выделить всё.   Ctrl+C — скопировать выделенное.')

    def copy(self,value):
        QApplication.clipboard().setText(value)
        self.status.setText('Скопировано в буфер обмена')
        self.status.setStyleSheet('color:#137451')
        self.timer.start(2400)

    def copy_all(self):
        if self.doc:
            self.copy(self.current_text())

    def current_text(self):
        if self.mode==2:
            return self.doc[2]
        text=self.doc[1]
        if self.doc[4] and (self.mode==1 or self.toggle.isChecked()):
            text+='\n\nТехнические данные\n'+'\n'.join(k+': '+v for k,v in self.doc[4])
        if self.mode==1:
            text+='\n\nИсходник\n'+self.doc[2]
        return text

    def show_details(self,opened):
        self.toggle.setText(('▾' if opened else '▸')+'   Технические данные')
        self.detail_card.setVisible(opened)

    def switch(self,index):
        self.mode=index
        for i,b in enumerate(self.tabs):
            b.setChecked(i==index)
        if index:
            self.body.setStyleSheet('font-family:monospace' if index==2 else '')
            self.body.setPlainText(self.current_text())
        self.stack.setCurrentIndex(2 if index else 1)
        self.hint()

    def choose(self):
        path,_=QFileDialog.getOpenFileName(self,'Открыть запрос','','Запросы (*.req *.csr *.p10 *.REQ *.CSR *.P10);;Все файлы (*)')
        if path:
            self.load(path)

    def load(self,path):
        try:
            if not Path(path).is_file():
                raise ValueError('Выберите обычный файл.')
            self.doc=read(path)
        except (OSError,ValueError) as error:
            QMessageBox.warning(self,'REQ Viewer','Не удалось открыть файл.\n'+str(error))
            return
        groups,_,_,fmt,details=self.doc
        self.setWindowTitle(Path(path).name+' — REQ Viewer')
        self.name.setText(Path(path).name)
        self.name.setToolTip(str(path))
        self.fmt.setText(fmt)
        self.toolbar.show()
        holder=QWidget()
        holder.setObjectName('main')
        groups_box=layout(holder,space=6,padding=(0,0,7,0))
        sections=([(None,details)] if details else [])+groups
        for i,(name,rows) in enumerate(sections):
            if i:
                groups_box.addSpacing(10)
            card=frame('card')
            if name is None:
                self.detail_card=card
                self.toggle=button('▸   Технические данные',self.show_details)
                self.toggle.setCheckable(True)
                self.toggle.setToolTip('Subject, идентификаторы OID, параметры и открытый ключ')
                groups_box.addWidget(self.toggle,0,Qt.AlignLeft)
                card.hide()
            else:
                groups_box.addWidget(label(name,'group'))
            box=layout(card,padding=(17,4,10,4))
            for j,(k,v) in enumerate(rows):
                if j:
                    line=frame('rule')
                    line.setFixedHeight(1)
                    box.addWidget(line)
                row=QHBoxLayout()
                row.setSpacing(11)
                key=label(k,'key')
                key.setWordWrap(True)
                key.setFixedWidth(177 if name is None else 231)
                row.addWidget(key)
                value=label(v,'value')
                if k.endswith('(HEX)'):
                    value.setStyleSheet('font-family:monospace; font-size:14px')
                value.setWordWrap(True)
                value.setTextInteractionFlags(Qt.TextSelectableByMouse|Qt.TextSelectableByKeyboard)
                value.setCursor(Qt.IBeamCursor)
                value.setMinimumWidth(1)
                value.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
                value.setAccessibleName(k)
                row.addWidget(value,1)
                copy=button('',lambda _,s=v:self.copy(s),'copy')
                copy.setIcon(self.icon)
                copy.setIconSize(QSize(21,21))
                copy.setFixedSize(35,29 if name is None else 34)
                copy.setToolTip('Копировать значение · '+k)
                copy.setAccessibleName('Копировать '+k)
                row.addWidget(copy)
                margin=1 if name is None else 5
                row.setContentsMargins(0,margin,0,margin)
                box.addLayout(row)
            groups_box.addWidget(card)
        groups_box.addStretch()
        self.scroll.setWidget(holder)
        self.scroll.verticalScrollBar().setValue(0)
        self.tabs[0].setEnabled(bool(groups))
        self.tabs[1].setEnabled(bool(groups))
        self.body.clear()
        self.switch(0 if groups else 2)

    def dragEnterEvent(self,event):
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self,event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self.load(url.toLocalFile())
                event.acceptProposedAction()
                break

if __name__=='__main__':
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    app=QApplication([sys.argv[0]])
    app.setApplicationName('REQ Viewer')
    app.setDesktopFileName('req-viewer')
    app.setStyle('Fusion')
    window=Viewer()
    window.show()
    if len(sys.argv)>1:
        window.load(sys.argv[1])
    sys.exit(app.exec_())

"""Run with 32/64-bit CPython 3.10 on Windows, after compile.ps1."""
from pathlib import Path
import msilib as m
from msilib import schema,sequence
import os,sys

os.chdir(Path(__file__).parent)
out=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
out.mkdir(parents=True,exist_ok=True)
name='REQ-Viewer-1.0.0.msi'
product='{1F17178B-9763-4412-BDE1-613832393B69}'
upgrade='{BE67DB4F-A81F-4FBC-B644-2E8CA8CC5C3C}'
component='{583F26E1-0E02-4D7B-A4EA-D5FEB3927D35}'
db=m.init_database(str(out/name),schema,'REQ Viewer',product,'1.0.0','REQ Viewer')
info=db.GetSummaryInformation(10)
info.SetProperty(m.PID_TEMPLATE,'Intel;1033')
info.SetProperty(m.PID_PAGECOUNT,405)
info.SetProperty(m.PID_WORDCOUNT,10)
info.Persist()
del info
def add(table,*rows):
    m.add_data(db,table,list(rows))

add('Property',('UpgradeCode',upgrade),('ARPPRODUCTICON','ViewerIcon.ico'),('INSTALLLEVEL','1'),
    ('ARPURLINFOABOUT','https://github.com/Tripswarlock/req-viewer'),
    ('SecureCustomProperties','OLDERFOUND;NEWERFOUND'),('ARPNOMODIFY','1'))
add('Upgrade',(upgrade,None,'1.0.0',None,513,None,'OLDERFOUND'),(upgrade,'1.0.0',None,None,2,None,'NEWERFOUND'))
add('LaunchCondition',('NOT NEWERFOUND OR Installed','A newer version of REQ Viewer is installed.'))
for table in sequence.tables:
    rows=[]
    for action,cond,seq in getattr(sequence,table):
        if seq<0:
            continue
        if action=='LaunchConditions':
            seq=300
        if action=='RemoveExistingProducts':
            seq=1501
        rows.append((action,cond,seq))
    add(table,*rows)
add('Directory',('TARGETDIR',None,'SourceDir'),('LocalAppDataFolder','TARGETDIR','.'),
    ('ProgramMenuFolder','TARGETDIR','.'),('INSTALLDIR','LocalAppDataFolder','REQVIE~1|ReqViewer'))
add('Component',('Viewer',component,'INSTALLDIR',4,None,'InstalledMarker'))
add('Feature',('Main',None,'REQ Viewer',None,1,1,None,0))
add('FeatureComponents',('Main','Viewer'))
cab=m.CAB('viewer.cab')
cab.append('ReqViewer.exe','ReqViewer.exe','ReqViewerExe')
add('File',('ReqViewerExe','Viewer','REQVIE~1.EXE|ReqViewer.exe',Path('ReqViewer.exe').stat().st_size,'1.0.0.2',None,512,1))
add('Icon',('ViewerIcon.ico',m.Binary('icon.ico')))
add('Shortcut',('ViewerMenu','ProgramMenuFolder','REQVIE~1|REQ Viewer','Viewer','[#ReqViewerExe]',None,'REQ Viewer',None,'ViewerIcon.ico',0,1,'INSTALLDIR'))
add('RemoveFile',('Folder','Viewer',None,'INSTALLDIR',2))

def reg(id,key,name,value):
    add('Registry',(id,1,'Software\\'+key,name,value,'Viewer'))
reg('InstalledMarker','ReqViewer','Version','1.0.0')
reg('Registered','RegisteredApplications','REQ Viewer',r'Software\ReqViewer\Capabilities')
reg('Friendly',r'ReqViewer\Capabilities','ApplicationName','REQ Viewer')
reg('Description',r'ReqViewer\Capabilities','ApplicationDescription','PKCS #10 certificate request viewer')
reg('AppIcon',r'ReqViewer\Capabilities','ApplicationIcon','"[#ReqViewerExe]",0')
prog=r'Classes\ReqViewer.Request'
app=r'Classes\Applications\ReqViewer.exe'
command='"[#ReqViewerExe]" "%1"'
reg('ProgName',prog,None,'Certificate request')
reg('ProgIcon',prog+r'\DefaultIcon',None,'"[#ReqViewerExe]",0')
reg('ProgFriendly',prog+r'\Application','ApplicationName','REQ Viewer')
reg('ProgOpen',prog+r'\shell\open\command',None,command)
reg('AppName',app,'FriendlyAppName','REQ Viewer')
reg('AppOpen',app+r'\shell\open\command',None,command)
for ext in ('req','csr','p10'):
    reg('Assoc'+ext,r'ReqViewer\Capabilities\FileAssociations','.'+ext,'ReqViewer.Request')
    reg('OpenWith'+ext,'Classes\\.'+ext+'\\OpenWithProgids','ReqViewer.Request','[EmptyString]')
    reg('Supports'+ext,app+r'\SupportedTypes','.'+ext,'[EmptyString]')
cab.commit(db)
db.Commit()
del db
print(out/name)

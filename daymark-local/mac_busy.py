"""Apple Calendar through a local EventKit app. Only busy intervals leave the helper."""
import datetime as dt
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import threading
from uuid import uuid4
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parent
HOME=Path.home()/'Library'/'Application Support'/'Daymark'
APP=HOME/'Daymark Calendar.app'
IPC=HOME/'bridge'
TZ=ZoneInfo('Asia/Shanghai')
LOCK=threading.Lock()
MESSAGES={
    'notDetermined':'首次读取需由你在 macOS 日历权限窗口确认。',
    'granted':'已获日历读取权限。只取忙闲时段，不修改日历。',
    'writeOnly':'目前只有写入权限，读取忙闲需要你允许日历访问。',
    'denied':'日历读取未获允许。可在系统设置的隐私与安全性中选择日历，或使用 ICS 文件。',
    'restricted':'这台设备限制了日历访问。可使用 ICS 文件。',
    'unavailable':'未找到本机日历读取器。可使用 ICS 文件。'
}

def install():
    if sys.platform!='darwin':
        raise RuntimeError("需要 macOS 14 或更新版本。")
    HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
    IPC.mkdir(mode=0o700,exist_ok=True)
    message='Daymark 只读取日历的忙闲时段，帮助你避开已有安排。不会读取会议标题、地点或参与人，不会新建、修改或删除任何日历事件。'
    info={'CFBundleName':'Daymark Calendar','CFBundleDisplayName':'Daymark 日历忙闲',
        'CFBundleIdentifier':'dev.akuya.daymark.calendar','CFBundleExecutable':'BusyReader',
        'CFBundleVersion':'1','CFBundleShortVersionString':'1.0','CFBundlePackageType':'APPL',
        'LSMinimumSystemVersion':'14.0','LSUIElement':True,
        'NSCalendarsFullAccessUsageDescription':message,'NSCalendarsUsageDescription':message}
    if APP.exists():
        print('Daymark Calendar 已安装，保留原授权。')
        return
    with tempfile.TemporaryDirectory(dir=HOME) as temp:
        bundle=Path(temp)/APP.name
        directory=bundle/'Contents'/'MacOS'
        directory.mkdir(parents=True)
        (directory.parent/'Info.plist').write_bytes(plistlib.dumps(info))
        subprocess.run(['/usr/bin/xcrun','swiftc','-O','-parse-as-library','-target','arm64-apple-macosx14.0',
                        str(ROOT/'BusyReader.swift'),'-o',str(directory/'BusyReader')],check=True)
        subprocess.run(['/usr/bin/codesign','--force','--sign','-',str(bundle)],check=True)
        subprocess.run(['/usr/bin/codesign','--verify','--strict',str(bundle)],check=True)
        bundle.rename(APP)
    print('已在当前用户的 Application Support/Daymark 内安装日历忙闲读取器。')


def intervals(rows, start, end):
    """Round outwards to the minute and merge overlaps. Source IDs never leave EventKit."""
    items=[]
    for raw_s,raw_e in sorted(rows):
        if raw_e<=raw_s: continue
        s=max(start,int(raw_s)//60*60)
        e=min(end,(int(raw_e)+59)//60*60)
        if e<=s: continue
        if items and items[-1][1]>=s:
            items[-1][1]=max(items[-1][1],e)
        else:items.append([s,e])
    def iso(value):
        return dt.datetime.fromtimestamp(value,TZ).isoformat(timespec='minutes')[:16]
    return [dict(id=f'mac-{s}-{e}',title='日历占用',start=iso(s),end=iso(e)) for s,e in items]


def request(command='status',anchor=None,days=28):
    if command not in ('status','read'):raise ValueError('未知日历操作。')
    if type(days) is not int or not 1<=days<=120:raise ValueError('请选择 1 到 120 天。')
    begin=dt.datetime.combine(dt.date.fromisoformat(anchor) if anchor else dt.datetime.now(TZ).date(),dt.time(),TZ)
    start=int(begin.timestamp())
    end=int((begin+dt.timedelta(days=days)).timestamp())
    if sys.platform!='darwin' or not APP.exists():
        return {'status':'unavailable','message':MESSAGES['unavailable']}
    with LOCK:
        IPC.mkdir(mode=0o700,exist_ok=True)
        token=str(uuid4()).upper()
        output=IPC/(token+'.json')
        try:
            subprocess.run(['/usr/bin/open','-n','-W','-g',str(APP),'--args',command,token,str(start),str(end)],
                           check=True,timeout=180 if command=='read' else 18,capture_output=True)
            response=json.loads(output.read_text())
        except (OSError,subprocess.SubprocessError,json.JSONDecodeError) as exc:
            raise ValueError('日历读取器没有返回结果。请检查 Mac 的授权窗口或改用 ICS 文件。') from exc
        finally:
            output.unlink(missing_ok=True)
    status=response['status']
    data={'status':status,'message':MESSAGES[status]}
    if command=='read':
        if status!='granted' or not response.get('read'):raise ValueError(MESSAGES[status])
        data.update(busy=intervals(response['times'],start,end),warnings=[],
                    fetchedAt=dt.datetime.now(TZ).isoformat(timespec='seconds'))
    return data


if __name__=='__main__':
    if sys.argv[1:]==['install']: install()
    else: print(request())

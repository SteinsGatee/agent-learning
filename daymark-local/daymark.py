"""Daymark on localhost. Calendar availability is read on demand and never persisted."""
from datetime import datetime, date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import threading
from urllib.parse import urlsplit

import agenda
import draft_logic
import knowledge
import mac_busy
import storage
import writing
from assistant_engine import Model
from runtime import ROOT

KB=ROOT.parents[1]/'akuya-knowledge'
HOST='127.0.0.1'
PORT=6491
FILES={'/':('index.html','text/html'),'/index.html':('index.html','text/html'),
       '/desk.css':('desk.css','text/css'),'/desk.js':('desk.js','text/javascript'),
       '/harbor.svg':('harbor.svg','image/svg+xml')}


def local_now():
    return datetime.now(mac_busy.TZ).replace(tzinfo=None)


class Documents:
    def __init__(self,root):
        self.root=root
        self.lock=threading.Lock()
        self.key=None

    def current(self,notes):
        with self.lock:
            files=[self.root/name for name in ('notes.json','paths.json','projects.json')]
            version=tuple(p.stat().st_mtime_ns for p in files)
            key=(version,notes)
            if key!=self.key:
                self.index=knowledge.Library(self.root,notes)
                public=[n['bv'] for n in json.loads(files[0].read_text())]
                self.ids=[n['id'] for n in notes]+public
                self.key=key
            return self.index,self.ids


class Daymark:
    def __init__(self,db,library=KB,calendar=mac_busy.request,engine=None,clock=local_now):
        self.store=storage.Workspace(Path(db))
        self.documents=Documents(Path(library))
        self.calendar=calendar
        self.clock=clock
        self.model=engine or Model()

    def availability(self,settings,anchor,days,*,ask=False):
        if self.calendar is None:
            return {'status':'unavailable','message':'当前工作区未启用 Mac 日历。'}
        if not ask and not settings.get('useMac',False):
            return {'status':'disabled','message':'自动读取已关闭。'}
        if not ask:
            status=self.calendar('status')
            if status['status']!='granted':return status
        result=self.calendar('read',anchor,days)
        if result['status']!='granted':raise ValueError(result['message'])
        return result

    def state(self,s=None):
        s=s if s is not None else self.store.read()
        now=self.clock()
        today=now.date().isoformat()
        index,ids=self.documents.current(s['notes'])
        try: cal=self.availability(s['settings'],today,28)
        except ValueError as ex: cal={'status':'unavailable','message':str(ex)}
        slots=cal.pop('busy',[])
        suggested=[]
        for key in [n['id'] for n in s['notes'][:1]]+['BV1WoeozgEyn','BV1TSmDzZEBT','BV1Y52nzjEFr']:
            if key in ids:suggested.append(index.get(key))
        if not suggested:suggested=[index.get(k) for k in ids[:3]]
        return {**s,'today':today,'now':now.isoformat(timespec='minutes'),
                'busy':s['busy']+slots,'calendar':{**cal,'count':len(slots)},
                'knowledge':index.stats(),'model':self.model.info(),'suggested':suggested[:3]}

    @staticmethod
    def hits(index,request,source_ids,auto):
        if not isinstance(source_ids,list) or any(not isinstance(i,str) for i in source_ids):
            raise ValueError('请选择资料库中的笔记。')
        query=' '.join(request.get(k,'').strip() for k in ['subject','prompt','facts']).strip()
        selected=[index.get(i,query) for i in dict.fromkeys(source_ids)]
        if not selected and auto and query:
            selected=index.search(query,limit=2)
        if not all(index.verify(h) for h in selected):raise ValueError('引用已更新，请重新读取笔记。')
        return selected

    def propose(self,data):
        settings=data['settings']
        first=date.fromisoformat(data['anchor'])
        days=data['days']
        if type(days) is not int or not 1<=days<=28:raise ValueError('请选择 1 到 28 天。')
        busy=[b for b in data['busy'] if not b['id'].startswith('mac-')]
        result=self.availability(settings,(first-timedelta(days=1)).isoformat(),days+2)
        extra=result.get('busy',[])
        # Preserve the calendar display outside the requested window in memory only.
        begin=(first-timedelta(days=1)).isoformat()+'T00:00'
        end=(first+timedelta(days=days+1)).isoformat()+'T00:00'
        if settings.get('useMac') and result['status']=='granted':
            busy.extend(b for b in data['busy'] if b['id'].startswith('mac-') and (b['end']<=begin or b['start']>=end))
            busy.extend(extra)
        answer=agenda.plan(data['tasks'],busy,settings,first.isoformat(),days,now=self.clock())
        answer['refreshedBusy']=busy
        if settings.get('useMac') and result['status']!='granted':
            answer['warnings'].insert(0,'本次未使用 Mac 忙闲。'+result['message'])
        return answer

    def handle(self,name,d=None):
        if name=='state':return self.state()
        if name=='backup':return self.store.backup()
        if name=='calendar/status':return self.calendar('status') if self.calendar else self.availability({},None,1)
        if name=='calendar/read':return self.availability({},d['anchor'],d['days'],ask=True)
        if name=='save':return self.state(self.store.save(d['rev'],d['patch']))
        if name=='restore':return self.state(self.store.restore(d['rev'],d['data']))
        if name=='route':return self.model.route(d['text'])
        if name=='plan':return self.propose(d)
        if name=='parse':return self.model.parse(d['text'],d['anchor'],d['settings'])
        if name=='ics/import':
            return {'busy':agenda.import_ics(d['content'],d['anchor'],120),'warnings':['只展开起始日起 120 天内的占用。']}
        if name=='ics/export':
            state=self.store.read()
            active={t['id'] for t in state['tasks'] if not t['done']}
            approved={(b['task'],b['start'],b['end']):b for b in state['blocks'] if b['task'] in active}
            pending=[(b['task'],b['start'],b['end']) for b in d['blocks']]
            if not pending or any(k not in approved for k in pending):
                raise ValueError('只能导出已确认、未完成的安排。')
            return {'content':agenda.export_ics([approved[k] for k in dict.fromkeys(pending)])}
        state=self.store.read()
        index,ids=self.documents.current(state['notes'])
        if name=='search':
            query=d['query'].strip()
            limit=max(1,min(int(d.get('limit',20)),500))
            hits=index.search(query,limit) if query else [index.get(i) for i in ids[:limit]]
            return {'hits':hits}
        if name=='note':return index.detail(d['id'])
        if name in ('check','draft'):
            request=d['request']
            hits=self.hits(index,request,d.get('sourceIds',[]),d.get('auto',False))
            if name=='check':
                prepared=draft_logic.prepare(request,state['profile'],hits)
                return {'warnings':writing.check(d['text'],prepared['request'],state['profile'],hits)}
            product=self.model.draft(request,state['profile'],hits)
            if d.get('auto') and not d.get('sourceIds'):
                note='按内容检索了 '+str(len(hits))+' 篇笔记，请核对是否适用。' if hits else '没有找到匹配依据，请手动选择笔记或补充事实。'
                product['warnings'].insert(0,note)
            return product
        raise ValueError('未知的本机操作。')


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,code,result,mime='application/json'):
        body=result if isinstance(result,bytes) else json.dumps(result,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def dispatch(self,post):
        host=self.server.authority
        if self.headers.get('Host')!=host or (post and self.headers.get('Origin')!='http://'+host):
            return self.reply(403,{'error':'请从本机 Daymark 页面操作。'})
        path=urlsplit(self.path).path
        if not post and path in FILES:
            file,mime=FILES[path]
            return self.reply(200,(ROOT/file).read_bytes(),mime)
        allowed={'save','restore','parse','plan','calendar/read','ics/import','ics/export',
                 'search','note','route','draft','check'} if post else {'state','backup','calendar/status'}
        name=path.removeprefix('/api/')
        if not path.startswith('/api/') or name not in allowed:
            return self.reply(404,{'error':'没有这个资源。'})
        try:
            data=None
            if post:
                if self.headers.get_content_type()!='application/json':
                    return self.reply(415,{'error':'需要 JSON。'})
                length=int(self.headers.get('Content-Length',0))
                if not 0<length<=16*1024*1024:raise ValueError('请检查本次请求的数据大小。')
                data=json.loads(self.rfile.read(length))
                if not isinstance(data,dict):raise ValueError('需要结构化参数。')
            value=self.server.desk.handle(name,data)
        except storage.Conflict as exc:return self.reply(409,{'error':str(exc)})
        except ValueError as exc:return self.reply(400,{'error':str(exc)})
        except (KeyError,TypeError,AttributeError,OverflowError):
            return self.reply(400,{'error':'请核对输入、笔记和时间范围。'})
        except Exception as exc:
            print(name,type(exc).__name__,flush=True)
            return self.reply(500,{'error':'本机服务处理失败，请检查工作区和模型是否就绪。'})
        self.reply(200,value)

    def do_GET(self):self.dispatch(False)
    def do_POST(self):self.dispatch(True)


def server(desk,port=PORT):
    app=ThreadingHTTPServer((HOST,port),Handler)
    app.desk=desk
    app.authority=f'{HOST}:{app.server_port}'
    return app


def start():
    if not (KB/'notes.json').exists():
        raise FileNotFoundError('请将 akuya-knowledge 放在 agent-learning 同级目录。')
    desk=Daymark(mac_busy.HOME/'personal.sqlite3')
    with server(desk) as app:
        print('Daymark · http://'+app.authority+'/',flush=True)
        try:app.serve_forever()
        except KeyboardInterrupt:pass


if __name__=='__main__':start()

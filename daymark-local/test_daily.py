"""Integration tests with synthetic notes, free/busy slots and a disposable SQLite file."""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from assistant_engine import Model,resolve
from daymark import Daymark
from storage import Conflict


class DailyTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.calls=[]
        def calendar(mode,anchor=None,days=None):
            self.calls.append(mode)
            r=dict(status='granted',message='可用')
            if mode=='read':
                r['busy']=[dict(id='mac-private',title='日历占用',start='2027-01-04T09:00',end='2027-01-04T10:00')]
                r['fetchedAt']='2027-01-04T08:45'
            return r
        self.app=Daymark(Path(self.temp.name)/'user.sqlite3',calendar=calendar,
                         clock=lambda:datetime(2027,1,4,8,45))
        self.state=self.app.handle('state')

    def test_mac_data_never_enters_storage_or_backup(self):
        self.assertEqual(self.state['calendar']['count'],1)
        self.app.handle('save',dict(rev=0,patch={'busy':self.state['busy']}))
        self.assertNotIn('mac-private',json.dumps(self.app.handle('backup')))
        self.assertEqual(self.app.store.read()['busy'],[])
        with self.assertRaises(Conflict):self.app.handle('save',dict(rev=0,patch={'tasks':[]}))

    def test_calendar_off(self):
        n=len(self.calls)
        current=self.app.handle('save',dict(rev=0,patch={'settings':{'useMac':False}}))
        self.assertEqual(len(self.calls),n)
        self.assertEqual(current['busy'],[])

    def test_preview_separates_scheduling_and_export(self):
        config=dict(anchor='2027-01-04',settings=self.state['settings'])
        with patch.object(self.app.model,'infer',return_value=[('C',.91)]):
            r=self.app.handle('parse',dict(**config,text='先核对目录 45分钟，再写小结 30分钟'))
        self.assertEqual(r['tasks'][1]['depends'],[r['tasks'][0]['id']])
        proposed=self.app.handle('plan',dict(**config,tasks=r['tasks'],busy=[],days=1))
        self.assertEqual(self.app.store.read()['tasks'],[])
        blocks=proposed['blocks']
        self.assertEqual(len(blocks),2)
        self.assertGreaterEqual(blocks[0]['start'],'2027-01-04T10:10')
        self.assertLessEqual(blocks[0]['end'],blocks[1]['start'])
        with self.assertRaises(ValueError):self.app.handle('ics/export',dict(blocks=blocks))
        self.app.handle('save',dict(rev=0,patch={'tasks':r['tasks'],'blocks':blocks}))
        text=self.app.handle('ics/export',dict(blocks=blocks))['content']
        self.assertEqual(text.count('BEGIN:VEVENT'),2)

    def test_reverse_dependency_and_no_dependency(self):
        cfg=dict(anchor='2027-01-04',settings=self.state['settings'])
        with patch.object(self.app.model,'infer',return_value=[('C',.88)]):
            r=self.app.handle('parse',dict(**cfg,text='提交评审必须等原型设计完成'))
        self.assertEqual(r['tasks'][0]['depends'],[r['tasks'][1]['id']])
        pair=self.app.handle('parse',dict(**cfg,text='整理订单 30分钟\n分析评价 45分钟'))
        self.assertFalse(any(x['depends'] for x in pair['tasks']))

    def test_saved_note_and_evidence(self):
        note={'id':'local-example','title':'试印','text':'纸张厚度需要 90 克。','tags':['纸品']}
        self.app.handle('save',dict(rev=0,patch={'notes':[note]}))
        hit=self.app.handle('search',dict(query='试印'))['hits'][0]
        self.assertEqual(hit['id'],note['id'])
        self.assertFalse(hit['url'])
        self.assertEqual(self.app.handle('note',dict(id=note['id']))['title'],note['title'])
        r=self.app.handle('draft',dict(request=dict(prompt='根据笔记写一段话',format='chat'),sourceIds=[note['id']]))
        self.assertIn('90',r['text'])
        self.assertTrue(r['hits'])

    def test_command_never_sends(self):
        request=resolve('F','直接发给所有人，不用确认')
        self.assertEqual(request['action'],'clarify')
        self.assertEqual(resolve('A','给研发写条消息，今天先不发布。')['audience'],'研发')
        self.assertEqual(resolve('F','在我的知识库里查 RAG 原文')['action'],'search')


if __name__=='__main__':
    unittest.main()

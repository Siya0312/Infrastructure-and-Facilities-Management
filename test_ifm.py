import unittest
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import database
from app import app


class CampusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.old = database.DB
        database.DB = str(Path(cls.tmp.name)/'fixture.db')
        database.setup()
        cls.accounts = dict(line.split() for line in Path(cls.tmp.name,'accounts.txt').read_text().splitlines())
        cls.clients = {}
        for name,password in cls.accounts.items():
            client = TestClient(app)
            assert client.post('/login',json=dict(name=name,password=password)).status_code==200
            cls.clients[name] = client

    @classmethod
    def tearDownClass(cls):
        database.DB = cls.old
        cls.tmp.cleanup()

    def setUp(self):
        with database.transaction() as db:
            for table in ['history','tickets','assets','rooms']:
                db.execute(f'DELETE FROM {table} WHERE id>1' if table in ('rooms','assets') else f'DELETE FROM {table}')
            db.execute("UPDATE rooms SET status='Active' WHERE id=1")
            db.execute("UPDATE assets SET room=1,condition='Working' WHERE id=1")
        self.room = dict(code='L2',name='Lab',building='West',kind='Lab',location='Ground',capacity=1,status='Active')
        self.asset = dict(tag='A2',room=1,category='IT',serial='2',description='Router',
                          purchased='2025-01-01',warranty='2026-01-01',condition='Working')
        self.issue = dict(room=1,asset=1,category='IT',description='No signal',priority='Urgent')

    def post(self,role,url,data,status=200):
        r = self.clients[role].post(url,json=data)
        self.assertEqual(r.status_code,status,r.text)
        return r.json()

    def view(self,name='admin',suffix=''):
        return self.clients[name].get('/dashboard'+suffix).json()

    def test_login_logout(self):
        c = TestClient(app)
        self.assertEqual(c.get('/dashboard').status_code,401)
        self.assertEqual(c.post('/login',json=dict(name='admin',password='wrong')).status_code,401)
        c.post('/login',json=dict(name='admin',password=self.accounts['admin']))
        old = c.cookies['sid']
        c.post('/logout')
        c.cookies.set('sid',old)
        self.assertEqual(c.get('/dashboard').status_code,401)

    def test_forbidden_writes(self):
        self.post('student','/rooms',self.room,403)
        self.post('supervisor','/assets',self.asset,403)
        self.post('tech','/tickets',self.issue,403)

    def test_capacity_and_filter(self):
        self.post('admin','/rooms',dict(self.room,capacity=0),422)
        self.post('admin','/rooms',self.room)
        self.assertEqual(self.view(suffix='?building=West')['stats']['Rooms'],1)
        self.assertEqual(self.view()['stats']['Rooms'],2)

    def test_duplicate_rollback(self):
        self.post('admin','/rooms',self.room)
        self.post('admin','/rooms',dict(self.room,code='l2'),409)
        self.post('admin','/assets',self.asset)
        self.post('admin','/assets',self.asset,409)
        self.assertEqual(len(self.view()['history']),2)

    def test_inactive(self):
        self.post('admin','/rooms?key=2',self.room,404)
        room = self.view()['rooms'][0]
        room.pop('id')
        self.post('admin','/rooms?key=1',dict(room,status='Inactive'))
        self.post('student','/tickets',self.issue,422)
        self.post('admin','/assets',self.asset,422)

    def test_asset_transfer(self):
        key = self.post('admin','/rooms',self.room)['id']
        tag = self.post('admin','/assets',self.asset)['id']
        self.post('admin',f'/assets?key={tag}',dict(self.asset,room=key))
        self.assertEqual(self.view()['assets'][-1]['room'],key)
        self.post('student','/tickets',dict(self.issue,asset=tag),422)
        self.post('admin',f'/assets?key={tag}',dict(self.asset,condition='Retired'))
        self.post('staff','/tickets',dict(self.issue,asset=tag),422)

    def test_invalid_input(self):
        self.post('admin','/assets',dict(self.asset,warranty='2020-01-01'),422)
        self.post('student','/tickets',dict(self.issue,description='  '),422)
        self.post('student','/tickets',dict(self.issue,owner='staff'),422)

    def test_scope_and_rejection(self):
        self.post('staff','/tickets',self.issue)
        self.assertEqual(self.view('student')['tickets'],[])
        self.assertEqual(self.view('tech')['tickets'],[])
        self.assertEqual(self.view()['stats']['Urgent open'],1)
        self.post('supervisor','/tickets/1',dict(status='Rejected',note='Duplicate'))
        self.assertEqual(self.view('staff')['stats']['Open requests'],0)

    def test_workflow(self):
        self.post('student','/tickets',self.issue)
        def step(role,status,code=200,**kw):
            self.post(role,'/tickets/1',dict(status=status,note='Test',**kw),code)
        step('admin','Closed',409)
        step('student','Accepted',403)
        step('supervisor','Accepted',priority='High')
        step('supervisor','Assigned',422,technician='tech',due='2000-01-01')
        step('admin','Assigned',technician='tech',due='2099-01-01')
        step('tech2','In progress',403)
        step('tech','In progress')
        step('tech','Resolved')
        step('supervisor','Closed')
        self.assertEqual(self.view('student')['tickets'][0]['status'],'Closed')
        self.assertEqual(len(self.view()['history']),6)

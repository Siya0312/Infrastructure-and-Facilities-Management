"""Additional integration checks for the two maintenance services."""
from datetime import date, timedelta
from unittest import TestCase
from fastapi.testclient import TestClient
from app import app
import database
import test_ifm


class MaintenanceTests(TestCase):
    # Reuse the isolated database and clients without discovering old tests twice.
    setUpClass = classmethod(test_ifm.CampusTests.setUpClass.__func__)
    tearDownClass = classmethod(test_ifm.CampusTests.tearDownClass.__func__)
    view = test_ifm.CampusTests.view
    post = test_ifm.CampusTests.post

    def setUp(self):
        test_ifm.CampusTests.setUp(self)
        with database.transaction() as db:
            db.execute("UPDATE users SET active=1 WHERE name='tech2'")
        ticket = self.post('student', '/tickets', self.issue)['id']
        self.url = f'/tickets/{ticket}'
        self.review = dict(status='Accepted', note='Verified', priority='High')
        self.order = dict(status='Assigned', note='Check cable', technician='tech',
                          due=date.today().isoformat())

    def assign(self):
        self.post('supervisor', self.url, self.review)
        self.post('supervisor', self.url, self.order)

    def test_review_permissions_and_validation(self):
        self.assertEqual(TestClient(app).post(self.url, json=self.review).status_code, 401)
        for actor in ['tech', 'staff', 'student']:
            self.post(actor, '/tickets/99999', self.review, 403)
            self.post(actor, self.url, self.review, 403)
        self.post('admin', self.url, dict(self.review, note='  '), 422)
        self.post('admin', self.url, dict(self.review, reviewer='supervisor'), 422)
        self.assertEqual(self.view()['reviews'], [])

    def test_rejection_is_terminal(self):
        self.post('admin', self.url, dict(self.review, status='Rejected'))
        self.post('admin', self.url, self.review, 409)
        self.post('admin', self.url, self.order, 409)
        state = self.view()
        self.assertEqual(state['reviews'][0]['priority'], 'Urgent')
        self.assertEqual(state['orders'], [])
        self.assertEqual(len(state['history']), 2)

    def test_assignment_guards(self):
        self.post('admin', self.url, self.order, 409)
        self.post('admin', self.url, self.review)
        with database.transaction() as db:
            db.execute("UPDATE users SET active=0 WHERE name='tech2'")
        yesterday = (date.today()-timedelta(days=1)).isoformat()
        for bad in [dict(technician='tech2'), dict(technician='student'),
                    dict(due=None), dict(due=yesterday), dict(note=' ')]:
            self.post('supervisor', self.url, dict(self.order, **bad), 422)
        self.assertEqual(self.view()['orders'], [])
        self.post('supervisor', self.url, self.order)
        self.post('supervisor', self.url, self.order, 409)
        self.assertEqual(len(self.view()['orders']), 1)

    def test_role_and_building_visibility(self):
        self.assign()
        for role in ['staff', 'student', 'tech2']:
            state = self.view(role)
            self.assertEqual((state['reviews'], state['orders']), ([], []))
            self.assertEqual(state["events"], [])
        self.assertEqual(self.view('tech')['reviews'], [])
        self.assertEqual(len(self.view('tech')['orders']), 1)
        for role in ['supervisor', 'admin', 'tech']:
            state = self.view(role, '?building=West')
            self.assertEqual((state['reviews'], state['orders']), ([], []))
            self.assertEqual(state["events"], [])

    def test_synchronized_lifecycle(self):
        self.assign()
        self.post('tech2', self.url, dict(status='In progress', note='Checking'), 403)
        for role, status in [('tech','In progress'), ('tech','Resolved'), ('admin','Closed')]:
            self.post(role, self.url, dict(status=status, note='Updated'))
            state = self.view()
            self.assertEqual(state['orders'][0]['status'], status)
            self.assertEqual(state['tickets'][0]['status'], status)
        database.setup()
        state = self.view()
        review, = state['reviews']
        self.assertTrue(review['created'])
        self.assertEqual((review['reviewer'],review['reason'],review['priority']),
                         ('supervisor','Verified','High'))
        self.assertEqual(state['orders'][0]['instructions'], 'Check cable')

    def test_migration_twice(self):
        with database.transaction() as db:
            db.execute('DROP TABLE reviews')
            db.execute('DROP TABLE task_events')
            db.execute('DROP TABLE work_orders')
            db.execute("""UPDATE tickets SET status='Assigned',technician='tech',
                          due='2030-01-01',note='Original'""")
        database.setup()
        database.setup()
        state = self.view()
        self.assertEqual(state['reviews'], [])
        order, = state['orders']
        self.assertEqual(order['instructions'], 'Original')
        self.post('tech', self.url, dict(status='In progress', note='Checking'))

    def test_audit_failure_rolls_back(self):
        self.post('admin', self.url, self.review)
        with database.transaction() as db:
            db.execute("""CREATE TRIGGER fail_log BEFORE INSERT ON history
                          BEGIN SELECT RAISE(ABORT,'test failure'); END""")
        try:
            self.post('admin', self.url, self.order, 409)
            state = self.view()
            self.assertEqual(state['orders'], [])
            self.assertEqual(state['tickets'][0]['status'], 'Accepted')
            self.assertEqual([e['action'] for e in state['events']], ['Accepted', 'Submitted'])
        finally:
            with database.transaction() as db:
                db.execute('DROP TRIGGER fail_log')

    def test_overdue_boundaries(self):
        for status, days, expected in [('Submitted',None,0), ('Assigned',1,0),
                                        ('Assigned',0,0), ('In progress',-1,1),
                                        ('Resolved',-1,0), ('Closed',-1,0), ('Rejected',-1,0)]:
            due = (date.today()+timedelta(days=days)).isoformat() if days is not None else None
            with database.transaction() as db:
                db.execute('UPDATE tickets SET status=?,due=?', (status,due))
            self.assertEqual(self.view()['stats']['Overdue requests'], expected)

    def test_tc04_eligible_assignment_history(self):
        self.post('supervisor', self.url, self.review)
        self.assertIn('tech', self.view()['tickets'][0]['eligible'])
        self.post('supervisor', self.url, self.order)
        view = self.view('tech')
        event = view['events'][0]
        self.assertEqual((event['actor'],event['old_status'],event['new_status']),
                         ('supervisor','Accepted','Assigned'))
        self.assertEqual((event['technician'], event['due'], event['note']),
                         ('tech', self.order['due'], 'Check cable'))
        self.assertEqual(view['orders'][0]['ticket'], view['tickets'][0]['id'])
        self.assertIn('Assigned', self.view()['history'][0]['detail'])

    def test_tc05_unavailable_staff_and_capacity_release(self):
        self.assign()
        for i in range(3):
            key = self.post('student','/tickets',self.issue)['id']
            path = f'/tickets/{key}'
            self.post('admin', path, self.review)
            if i < 2:
                self.post('admin', path, self.order)
        self.assertEqual(self.view()['tickets'][-1]['eligible'], ['tech2'])
        error = self.post('admin',path,self.order,422)
        self.assertIn('unavailable', error['detail'].lower())
        self.assertEqual(self.view()['tickets'][-1]['status'], 'Accepted')
        self.post('admin', path, dict(status='Deferred', note='Queue'),409)
        self.post('tech',self.url,dict(status='In progress', note='Started'))
        self.post('tech',self.url,dict(status='Resolved', note='Done'))
        self.post('admin',path,self.order)
        self.assertEqual(len(self.view('tech')['orders']), 4)

    def test_tc06_valid_progress_and_timestamp(self):
        from datetime import datetime
        self.assign()
        self.post('tech', self.url, dict(status='In progress',note='Inspecting',materials='HDMI cable'))
        state = self.view('supervisor')
        event = state['events'][0]
        self.assertIsInstance(datetime.fromisoformat(event['created']), datetime)
        self.assertEqual((event['actor'],event['old_status'],event['new_status']),
                         ('tech','Assigned','In progress'))
        self.assertEqual((event['note'],event['materials']),('Inspecting','HDMI cable'))
        self.assertEqual(state['orders'][0]['status'], 'In progress')

    def test_tc07_skipped_transition_is_atomic(self):
        self.assign()
        before = self.view()
        self.post('tech',self.url,dict(status='Resolved',note='Skipped start'),409)
        after = self.view()
        for field in ('tickets','orders','events','history'):
            self.assertEqual(after[field], before[field])

    def test_category_and_deferral(self):
        for category, expected in [('eLeCTriCal',['tech']), ('Unlisted',[])]:
            key = self.post('student','/tickets',dict(self.issue,category=category))['id']
            path = f'/tickets/{key}'
            self.post('admin',path,self.review)
            row = next(t for t in self.view()['tickets'] if t['id']==key)
            self.assertEqual(row['eligible'], expected)
            self.post('admin',path,dict(self.order,technician='tech2'),422)
        self.post('supervisor',path,dict(status='Deferred',note='No specialist'))
        state = self.view()
        event = state['events'][0]
        self.assertEqual((event['new_status'], event['action'],event['note']),
                         ('Accepted','Deferred','No specialist'))
        self.assertEqual(state['orders'], [])

    def test_block_reason_resume_complete(self):
        self.assign()
        self.post('tech',self.url,dict(status='In progress',note='Checking'))
        self.post('tech',self.url,dict(status='Blocked',note='  '),422)
        self.post('tech',self.url,dict(status='Blocked',note='Need parts'))
        self.assertEqual(self.view()['orders'][0]['status'], 'Blocked')
        self.post('tech',self.url,dict(status='Resolved',note='Done'),409)
        self.post('tech',self.url,dict(status='In progress',note='Resumed'))
        self.post('tech',self.url,dict(status='Resolved',note='Fixed',materials='Adapter'))
        events = self.view()['events']
        self.assertEqual(events[2]['note'],'Need parts')
        self.assertEqual(events[1]['old_status'],'Blocked')
        self.assertEqual(events[0]['materials'],'Adapter')

    def test_reassignment_stale_guard_and_isolation(self):
        self.assign()
        self.post('tech',self.url,dict(status='Blocked',note='Unavailable'))
        change = dict(self.order,status='Reassigned',technician='tech2',expected_technician='tech')
        self.post('supervisor',self.url,change)
        self.post('admin',self.url,dict(change,technician='tech'),409)
        self.post('tech',self.url,dict(status='In progress',note='Starting'),403)
        for key in ['tickets','orders','events']:
            self.assertEqual(self.view('tech')[key], [])
        current = self.view('tech2')
        self.assertEqual(current['orders'][0]['status'], 'Assigned')
        self.assertEqual([e['technician'] for e in current['events'][:2]], ['tech2','tech'])
        self.post('tech2',self.url,dict(status='In progress',note='Starting'))

    def test_technician_cannot_change_priority_or_assign(self):
        self.assign()
        self.post('tech',self.url,dict(self.order,status='Reassigned',technician='tech2'),403)
        self.post('tech',self.url,dict(status='In progress',note='Start',priority='Normal'),422)
        self.assertEqual(self.view()['tickets'][0]['priority'],'High')

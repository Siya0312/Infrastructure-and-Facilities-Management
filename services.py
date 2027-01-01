from datetime import date
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from auth import allow


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1,
                              str_max_length=300, extra='forbid')


class Room(Form):
    code: str
    name: str
    building: str
    kind: str
    location: str
    capacity: int = Field(ge=1,le=10000)
    status: Literal['Active','Inactive']


class Asset(Form):
    tag: str
    category: str
    description: str
    serial: str
    room: int
    purchased: date
    warranty: date
    condition: Literal['Working','Faulty','Retired']


Priority = Literal['Normal','High','Urgent']


class Issue(Form):
    room: int
    asset: int | None = None
    category: str
    priority: Priority
    description: str


class Action(Form):
    status: Literal['Accepted','Rejected','Assigned','Reassigned','Deferred',
                    'In progress','Blocked','Resolved','Closed']
    materials: str | None = None
    expected_technician: str | None = None
    note: str
    priority: Priority | None = None
    technician: str | None = None
    due: date | None = None


def audit(db,user,entity,key,detail):
    db.execute("INSERT INTO history(actor,entity,ref,detail) VALUES(?,?,?,?)",
               (user['name'],entity,key,detail))
    return {'id':key}


def active_room(db,key):
    if not db.execute("SELECT id FROM rooms WHERE id=? AND status='Active'",(key,)).fetchone():
        raise HTTPException(422,'Select an active room')


def persist_registry(db,user,data,key):
    # Only fixed schema names and validated model fields become SQL identifiers.
    table = {Room:'rooms', Asset:'assets'}[type(data)]
    values = data.model_dump(mode='json')
    if key is None:
        fields = ','.join(values)
        slots = ','.join('?' for _ in values)
        sql = f"INSERT INTO {table}({fields}) VALUES({slots})"
        key = db.execute(sql,tuple(values.values())).lastrowid
    else:
        fields = ','.join(f'{name}=?' for name in values)
        sql = f"UPDATE {table} SET {fields} WHERE id=?"
        if not db.execute(sql,(*values.values(),key)).rowcount:
            raise HTTPException(404,'Record missing')
    return audit(db,user,table,key,str(values))


def save_room(db,user,data,key):
    allow(user,'admin')
    return persist_registry(db,user,data,key)


def save_asset(db,user,data,key):
    allow(user,'admin')
    active_room(db,data.room)
    if data.warranty < data.purchased:
        raise HTTPException(422,'Warranty ends before purchase')
    return persist_registry(db,user,data,key)


def report(db,user,data):
    allow(user,'student','staff')
    active_room(db,data.room)
    if data.asset is not None and not db.execute(
        "SELECT id FROM assets WHERE id=? AND room=? AND condition!='Retired'",
        (data.asset,data.room)).fetchone():
        raise HTTPException(422,'Asset unavailable in this room')
    key = db.execute("""INSERT INTO tickets(owner,room,asset,category,priority,description)
                        VALUES(?,?,?,?,?,?)""",(user['name'],*data.model_dump().values())).lastrowid
    log_event(db,user,key,'Submitted',None,'Submitted',data.description)
    return audit(db,user,'tickets',key,'Submitted')


def log_event(db,user,key,action,old,new,note,materials=None,technician=None,due=None):
    db.execute("""INSERT INTO task_events
                  (ticket,actor,action,old_status,new_status,note,materials,technician,due)
                  VALUES(?,?,?,?,?,?,?,?,?)""",
               (key,user['name'],action,old,new,note,materials,technician,due))


# Demo policy. Unknown categories stay queued until a skill is configured.
SKILLS = {'tech': {'it','av','electrical','hvac','projector'},
          'tech2': {'it','networking','plumbing','civil'}}
MAX_OPEN_ORDERS = 3


def available_staff(db):
    return [r['name'] for r in db.execute("""
        SELECT u.name FROM users u LEFT JOIN work_orders w
        ON u.name=w.technician AND w.status IN ('Assigned','In progress','Blocked')
        WHERE u.active=1 AND u.role='tech'
        GROUP BY u.name HAVING COUNT(w.id) < ? ORDER BY u.name""",(MAX_OPEN_ORDERS,))]


def eligible_staff(ticket, available):
    category = ticket['category'].strip().casefold()
    return [name for name in available
            if name != ticket['technician'] and category in SKILLS.get(name,())]


def record_review(db, user, key, data, priority):
    if data.status == 'Accepted' and data.priority:
        priority = data.priority
    db.execute("""INSERT INTO reviews(ticket,reviewer,decision,priority,reason)
                  VALUES(?,?,?,?,?)""",
               (key, user['name'], data.status, priority, data.note))
    return priority


def issue_order(db, row, data):
    if not data.due or data.due < date.today():
        raise HTTPException(422,'Choose today or a later due date')
    if data.technician not in eligible_staff(row,available_staff(db)):
        raise HTTPException(422,'Technician unavailable, unsuitable or already assigned here')
    due = data.due.isoformat()
    if data.status == 'Assigned':
        db.execute("""INSERT INTO work_orders(ticket,technician,due,instructions,status)
                      VALUES(?,?,?,?,'Assigned')""", (row['id'], data.technician, due, data.note))
    else:
        sync_order(db,row,'Assigned',data.technician,due,data.note)
    return data.technician, due


def sync_order(db,row,status,technician,due,instructions=None):
    changed = db.execute("""UPDATE work_orders SET status=?, technician=?, due=?,
                            instructions=COALESCE(?,instructions)
                            WHERE ticket=? AND technician=? AND status=?""",
                         (status,technician,due,instructions,row['id'],row['technician'],row['status']))
    if changed.rowcount != 1:
        raise HTTPException(409,'Missing or inconsistent work order')


TRANSITIONS = {'Submitted':{'Accepted','Rejected'}, 'Accepted':{'Assigned','Deferred'},
               'Assigned':{'In progress','Blocked','Reassigned'}, 'In progress':{'Blocked','Resolved'},
               'Blocked':{'In progress','Reassigned'}, 'Resolved':{'Closed'}}
PROGRESS = {'In progress','Blocked','Resolved'}


def advance(db,user,key,data):
    action = data.status
    if action in PROGRESS:
        allow(user,'tech')
        row = db.execute("SELECT * FROM tickets WHERE id=? AND technician=?", (key,user['name'])).fetchone()
        if not row:
            raise HTTPException(403,'Not your assignment')
    else:
        allow(user,'admin','supervisor')
        row = db.execute("SELECT * FROM tickets WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404,'Request missing')
    if action not in TRANSITIONS.get(row['status'],()):
        raise HTTPException(409,'Invalid transition. Refresh the request and check its current status.')
    if action == 'Reassigned' and data.expected_technician is not None and data.expected_technician != row['technician']:
        raise HTTPException(409,'The assignee changed. Refresh the request.')
    if data.materials is not None and action not in PROGRESS:
        raise HTTPException(422,'Record materials with a progress update')
    if action in PROGRESS and any(x is not None for x in (data.priority,data.technician,data.due)):
        raise HTTPException(422,'Only managers can change assignment details')
    tech, due, priority = row['technician'],row['due'],row['priority']
    target = action
    if action in ('Accepted','Rejected'):
        priority = record_review(db,user,key,data,priority)
    elif action == 'Deferred':
        if eligible_staff(row,available_staff(db)):
            raise HTTPException(409,'Suitable staff are available. Refresh the request.')
        target = 'Accepted'
    elif action in ('Assigned','Reassigned'):
        tech, due = issue_order(db,row,data)
        target = 'Assigned'
    else:
        sync_order(db,row,target,tech,due)
    db.execute("UPDATE tickets SET status=?,technician=?,due=?,priority=?,note=? WHERE id=?",
               (target,tech,due,priority,data.note,key))
    log_event(db,user,key,action,row['status'],target,data.note,data.materials,tech,due)
    return audit(db,user,'tickets',key,f'{action} / {priority} / {tech or "-"} / {data.note}')


def dashboard(db,user,building):
    def rows(sql,*args):
        return [dict(row) for row in db.execute(sql,args)]
    role = user['role']
    manager = role in ('admin','supervisor')
    rooms = rows('SELECT * FROM rooms ORDER BY code')
    visible = [r for r in rooms if not building or r['building']==building]
    ids = {r['id'] for r in visible}
    assets = [a for a in rows('SELECT * FROM assets') if a['room'] in ids]
    if not manager:
        assets = [dict(id=a['id'],tag=a['tag'],room=a['room']) for a in assets
                  if a['condition']!='Retired']
    query = "SELECT * FROM tickets"
    args = []
    if not manager:
        query += " WHERE technician=?" if role=='tech' else " WHERE owner=?"
        args.append(user['name'])
    tickets = [t for t in rows(query+" ORDER BY CASE priority WHEN 'Urgent' THEN 0 WHEN 'High' THEN 1 ELSE 2 END,id",*args)
               if t['room'] in ids]
    opened = [t for t in tickets if t['status'] not in ('Closed','Rejected','Resolved')]
    stats = {'Rooms':len(visible),'Assets':len(assets),'Open requests':len(opened),
             'Urgent open':sum(t['priority']=='Urgent' for t in opened)}
    stats['Overdue requests'] = sum(bool(t['due']) and t['due'] < date.today().isoformat() for t in opened)
    ticket_ids = {t['id'] for t in tickets}
    reviews, orders, events = [], [], []
    if manager:
        available = available_staff(db)
        for ticket in tickets:
            ticket['eligible'] = eligible_staff(ticket,available)
        reviews = [r for r in rows("SELECT * FROM reviews ORDER BY ticket DESC")
                   if r['ticket'] in ticket_ids]
    if manager or role == 'tech':
        events = [e for e in rows("SELECT * FROM task_events ORDER BY id DESC")
                  if e['ticket'] in ticket_ids]
        orders = [o for o in rows("SELECT * FROM work_orders ORDER BY due,id")
                  if o['ticket'] in ticket_ids and (manager or o['technician'] == user['name'])]
    return dict(**user,rooms=visible,assets=assets,tickets=tickets,stats=stats,
                reviews=reviews,orders=orders,events=events,
                buildings=sorted({r['building'] for r in rooms}),
                technicians=[r['name'] for r in rows("SELECT name FROM users WHERE role='tech' AND active=1")] if manager else [],
                history=rows("SELECT * FROM history ORDER BY id DESC LIMIT 30") if manager else [])

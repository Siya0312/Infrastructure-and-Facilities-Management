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
    status: Literal['Accepted','Rejected','Assigned','In progress','Resolved','Closed']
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


def save_room(db,user,data,key):
    allow(user,'admin')
    values = data.model_dump(mode='json')
    if key is None:
        key = db.execute("INSERT INTO rooms(code,name,building,kind,location,capacity,status) VALUES(?,?,?,?,?,?,?)",
                         tuple(values.values())).lastrowid
    else:
        result = db.execute("UPDATE rooms SET code=?,name=?,building=?,kind=?,location=?,capacity=?,status=? WHERE id=?",
                            (*values.values(),key))
        if not result.rowcount:
            raise HTTPException(404,'Record missing')
    return audit(db,user,'rooms',key,str(values))


def save_asset(db,user,data,key):
    allow(user,'admin')
    active_room(db,data.room)
    if data.warranty < data.purchased:
        raise HTTPException(422,'Warranty ends before purchase')
    values = data.model_dump(mode='json')
    if key is None:
        key = db.execute("INSERT INTO assets(tag,category,description,serial,room,purchased,warranty,condition) VALUES(?,?,?,?,?,?,?,?)",
                         tuple(values.values())).lastrowid
    else:
        result = db.execute("UPDATE assets SET tag=?,category=?,description=?,serial=?,room=?,purchased=?,warranty=?,condition=? WHERE id=?",
                            (*values.values(),key))
        if not result.rowcount:
            raise HTTPException(404,'Record missing')
    return audit(db,user,'assets',key,str(values))


def report(db,user,data):
    allow(user,'student','staff')
    active_room(db,data.room)
    if data.asset is not None and not db.execute(
        "SELECT id FROM assets WHERE id=? AND room=? AND condition!='Retired'",
        (data.asset,data.room)).fetchone():
        raise HTTPException(422,'Asset unavailable in this room')
    key = db.execute("""INSERT INTO tickets(owner,room,asset,category,priority,description)
                        VALUES(?,?,?,?,?,?)""",(user['name'],*data.model_dump().values())).lastrowid
    return audit(db,user,'tickets',key,'Submitted')


def advance(db,user,key,data):
    row = db.execute("SELECT * FROM tickets WHERE id=?",(key,)).fetchone()
    if not row:
        raise HTTPException(404,'Request missing')
    target = data.status
    if target in ('In progress','Resolved'):
        allow(user,'tech')
        if row['technician'] != user['name']:
            raise HTTPException(403,'Not your assignment')
    else:
        allow(user,'admin','supervisor')
    transitions = {'Submitted':['Accepted','Rejected'],'Accepted':['Assigned'],
                   'Assigned':['In progress'],'In progress':['Resolved'],'Resolved':['Closed']}
    if target not in transitions.get(row['status'],[]):
        raise HTTPException(409,'Invalid transition')
    tech, due, priority = row['technician'],row['due'],row['priority']
    if target == 'Accepted' and data.priority:
        priority = data.priority
    if target == 'Assigned':
        if not data.due or data.due < date.today() or not db.execute(
            "SELECT name FROM users WHERE name=? AND active=1 AND role='tech'",(data.technician,)).fetchone():
            raise HTTPException(422,'Select an active technician and valid due date')
        tech, due = data.technician, data.due.isoformat()
    db.execute("UPDATE tickets SET status=?,technician=?,due=?,priority=?,note=? WHERE id=?",
               (target,tech,due,priority,data.note,key))
    return audit(db,user,'tickets',key,f'{target} / {priority} / {tech or "-"} / {data.note}')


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
    return dict(**user,rooms=visible,assets=assets,tickets=tickets,stats=stats,
                buildings=sorted({r['building'] for r in rooms}),
                technicians=[r['name'] for r in rows("SELECT name FROM users WHERE role='tech' AND active=1")] if manager else [],
                history=rows("SELECT * FROM history ORDER BY id DESC LIMIT 30") if manager else [])

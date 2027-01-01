from datetime import date
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from auth import allow


# ==================================================
# INPUT VALIDATION MODELS
# ==================================================

class Form(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        str_min_length=1,
        str_max_length=300,
        extra='forbid'
    )


class Room(Form):
    code: str
    name: str
    building: str
    kind: str
    location: str
    capacity: int = Field(ge=1, le=10000)
    status: Literal['Active', 'Inactive']


class Asset(Form):
    tag: str
    category: str
    description: str
    serial: str
    room: int
    purchased: date
    warranty: date
    condition: Literal['Working', 'Faulty', 'Retired']


Priority = Literal['Normal', 'High', 'Urgent']


class Issue(Form):
    room: int
    asset: int | None = None
    category: str
    priority: Priority
    description: str


class Action(Form):
    status: Literal[
        'Accepted',
        'Rejected',
        'Assigned',
        'In progress',
        'Resolved',
        'Closed'
    ]
    note: str
    priority: Priority | None = None
    technician: str | None = None
    due: date | None = None


# ==================================================
# AUDIT LOGGING SERVICE
# ==================================================

def audit(db, user, entity, key, detail):

    db.execute(
        """
        INSERT INTO history(actor, entity, ref, detail)
        VALUES(?,?,?,?)
        """,
        (user['name'], entity, key, detail)
    )

    return {'id': key}


# ==================================================
# ROOM VALIDATION
# ==================================================

def active_room(db, key):

    room = db.execute(
        """
        SELECT id FROM rooms
        WHERE id=? AND status='Active'
        """,
        (key,)
    ).fetchone()

    if not room:
        raise HTTPException(
            422,
            'Select an active room'
        )


# ==================================================
# SHARED DATABASE OPERATION
# AI-ASSISTED REFACTORING - EXTRACT METHOD
# ==================================================

def persist_registry(db, user, data, key):

    table = {
        Room: 'rooms',
        Asset: 'assets'
    }[type(data)]

    values = data.model_dump(mode='json')

    if key is None:

        fields = ','.join(values)
        slots = ','.join('?' for _ in values)

        sql = (
            f"INSERT INTO {table}({fields}) "
            f"VALUES({slots})"
        )

        key = db.execute(
            sql,
            tuple(values.values())
        ).lastrowid

    else:

        fields = ','.join(
            f'{name}=?' for name in values
        )

        sql = (
            f"UPDATE {table} SET {fields} "
            f"WHERE id=?"
        )

        result = db.execute(
            sql,
            (*values.values(), key)
        )

        if not result.rowcount:
            raise HTTPException(
                404,
                'Record missing'
            )

    return audit(
        db,
        user,
        table,
        key,
        str(values)
    )


# ==================================================
# FACILITY MANAGEMENT SERVICE
# ==================================================

def save_room(db, user, data, key):

    allow(user, 'admin')

    return persist_registry(
        db,
        user,
        data,
        key
    )


# ==================================================
# ASSET MANAGEMENT SERVICE
# ==================================================

def save_asset(db, user, data, key):

    allow(user, 'admin')

    active_room(db, data.room)

    if data.warranty < data.purchased:

        raise HTTPException(
            422,
            'Warranty ends before purchase'
        )

    return persist_registry(
        db,
        user,
        data,
        key
    )


# ==================================================
# MAINTENANCE REQUEST SERVICE
# ==================================================

def report(db, user, data):

    allow(user, 'student', 'staff')

    active_room(db, data.room)

    if data.asset is not None:

        asset = db.execute(
            """
            SELECT id FROM assets
            WHERE id=?
            AND room=?
            AND condition!='Retired'
            """,
            (data.asset, data.room)
        ).fetchone()

        if not asset:
            raise HTTPException(
                422,
                'Asset unavailable in this room'
            )

    key = db.execute(
        """
        INSERT INTO tickets(
            owner,
            room,
            asset,
            category,
            priority,
            description
        )
        VALUES(?,?,?,?,?,?)
        """,
        (
            user['name'],
            data.room,
            data.asset,
            data.category,
            data.priority,
            data.description
        )
    ).lastrowid

    return audit(
        db,
        user,
        'tickets',
        key,
        'Submitted'
    )


# ==================================================
# MAINTENANCE WORKFLOW MANAGEMENT
# ==================================================

def advance(db, user, key, data):

    row = db.execute(
        """
        SELECT * FROM tickets
        WHERE id=?
        """,
        (key,)
    ).fetchone()

    if not row:

        raise HTTPException(
            404,
            'Request missing'
        )

    target = data.status

    # Role-based authorization

    if target in ('In progress', 'Resolved'):

        allow(user, 'tech')

        if row['technician'] != user['name']:

            raise HTTPException(
                403,
                'Not your assignment'
            )

    else:

        allow(user, 'admin', 'supervisor')

    # Valid workflow transitions

    transitions = {
        'Submitted': ['Accepted', 'Rejected'],
        'Accepted': ['Assigned'],
        'Assigned': ['In progress'],
        'In progress': ['Resolved'],
        'Resolved': ['Closed']
    }

    if target not in transitions.get(
        row['status'], []
    ):

        raise HTTPException(
            409,
            'Invalid transition'
        )

    tech = row['technician']
    due = row['due']
    priority = row['priority']

    # Supervisor priority management

    if target == 'Accepted' and data.priority:

        priority = data.priority

    # Technician assignment

    if target == 'Assigned':

        technician = db.execute(
            """
            SELECT name FROM users
            WHERE name=?
            AND active=1
            AND role='tech'
            """,
            (data.technician,)
        ).fetchone()

        if (
            not data.due
            or data.due < date.today()
            or not technician
        ):

            raise HTTPException(
                422,
                'Select an active technician and valid due date'
            )

        tech = data.technician
        due = data.due.isoformat()

    # Update maintenance request

    db.execute(
        """
        UPDATE tickets
        SET status=?,
            technician=?,
            due=?,
            priority=?,
            note=?
        WHERE id=?
        """,
        (
            target,
            tech,
            due,
            priority,
            data.note,
            key
        )
    )

    return audit(
        db,
        user,
        'tickets',
        key,
        f'{target} / {priority} / {tech or "-"} / {data.note}'
    )


# ==================================================
# INFRASTRUCTURE DASHBOARD SERVICE
# ==================================================

def dashboard(db, user, building):

    def rows(sql, *args):

        return [
            dict(row)
            for row in db.execute(sql, args)
        ]

    role = user['role']

    manager = role in (
        'admin',
        'supervisor'
    )

    # Fetch all facilities

    rooms = rows(
        'SELECT * FROM rooms ORDER BY code'
    )

    # Apply building filter

    visible = [
        r for r in rooms
        if not building
        or r['building'] == building
    ]

    ids = {
        r['id'] for r in visible
    }

    # Fetch assets

    assets = [
        a for a in rows('SELECT * FROM assets')
        if a['room'] in ids
    ]

    # Restrict asset information for non-managers

    if not manager:

        assets = [
            dict(
                id=a['id'],
                tag=a['tag'],
                room=a['room']
            )
            for a in assets
            if a['condition'] != 'Retired'
        ]

    # Fetch role-specific maintenance requests

    query = "SELECT * FROM tickets"

    args = []

    if not manager:

        if role == 'tech':

            query += " WHERE technician=?"

        else:

            query += " WHERE owner=?"

        args.append(user['name'])

    # Sort requests according to priority

    tickets = [
        t for t in rows(
            query +
            """
            ORDER BY CASE priority
                WHEN 'Urgent' THEN 0
                WHEN 'High' THEN 1
                ELSE 2
            END, id
            """,
            *args
        )
        if t['room'] in ids
    ]

    # Identify open maintenance requests

    opened = [
        t for t in tickets
        if t['status'] not in (
            'Closed',
            'Rejected',
            'Resolved'
        )
    ]

    # ==================================================
    # OVERDUE MAINTENANCE REQUEST COUNTER
    # ==================================================

    overdue_count = 0

    today = date.today()

    for ticket in opened:

        if ticket['due']:

            due_date = date.fromisoformat(
                ticket['due']
            )

            if due_date < today:

                overdue_count += 1

    # ==================================================
    # DASHBOARD STATISTICS
    # ==================================================

    stats = {

        'Rooms': len(visible),

        'Assets': len(assets),

        'Open requests': len(opened),

        'Urgent open': sum(
            t['priority'] == 'Urgent'
            for t in opened
        ),

        'Overdue Requests': overdue_count
    }

    # Fetch available technicians

    technicians = []

    if manager:

        technicians = [
            r['name']
            for r in rows(
                """
                SELECT name FROM users
                WHERE role='tech'
                AND active=1
                """
            )
        ]

    # Fetch audit history

    history = []

    if manager:

        history = rows(
            """
            SELECT * FROM history
            ORDER BY id DESC
            LIMIT 30
            """
        )

    # Return complete dashboard information

    return dict(
        **user,
        rooms=visible,
        assets=assets,
        tickets=tickets,
        stats=stats,
        buildings=sorted({
            r['building']
            for r in rooms
        }),
        technicians=technicians,
        history=history
    )
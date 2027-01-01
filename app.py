import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
import auth
import services as svc
from database import transaction

app = FastAPI(title="Campus IFM • 22")


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name('index.html'))


@app.post("/login")
def login(data: auth.Login, response: Response):
    with transaction() as db:
        return auth.login(data,response,db)


@app.post("/logout")
def logout(request: Request,response: Response):
    with transaction() as db:
        db.execute("DELETE FROM sessions WHERE token=?",(request.cookies.get('sid'),))
    response.delete_cookie('sid')
    return {'signed_out':True}


@app.get("/dashboard")
def dashboard(request: Request, building: str=''):
    with transaction() as db:
        return svc.dashboard(db,auth.identity(request,db),building)


def save(request,operation,*args):
    try:
        with transaction() as db:
            return operation(db,auth.identity(request,db),*args)
    except sqlite3.IntegrityError as error:
        raise HTTPException(409,'Change not saved. Check for a duplicate record or a conflicting update.') from error


@app.post('/rooms')
def rooms(request: Request, data: svc.Room, key: int | None=None):
    return save(request,svc.save_room,data,key)


@app.post('/assets')
def assets(request: Request, data: svc.Asset, key: int | None=None):
    return save(request,svc.save_asset,data,key)


@app.post('/tickets')
def tickets(request: Request, data: svc.Issue):
    return save(request,svc.report,data)


@app.post('/tickets/{key}')
def advance(request: Request, key: int, data: svc.Action):
    return save(request,svc.advance,key,data)

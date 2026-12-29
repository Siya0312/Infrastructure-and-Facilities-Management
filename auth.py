import hmac
import secrets
import time
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field
from database import digest


class Login(BaseModel):
    name: str = Field(max_length=60)
    password: str = Field(max_length=256)


def login(data: Login, response: Response, db):
    user = db.execute("SELECT * FROM users WHERE name=?", (data.name,)).fetchone()
    actual = digest(data.password, user['salt'] if user else bytes(16))
    if not user or not user['active'] or not hmac.compare_digest(actual,user['hash']):
        raise HTTPException(401, "Invalid credentials")
    key = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
    db.execute("INSERT INTO sessions VALUES(?,?,?)", (key,data.name,int(time.time())+3600))
    response.set_cookie("sid",key,httponly=True,samesite="strict",max_age=3600)
    return {"role":user['role']}


def identity(request: Request, db):
    user = db.execute("""SELECT name,role FROM sessions JOIN users USING(name)
                       WHERE token=? AND active=1 AND expires>?""",
                      (request.cookies.get('sid'),time.time())).fetchone()
    if not user:
        raise HTTPException(401,"Sign in again")
    return dict(user)


def allow(user,*roles):
    if user['role'] not in roles:
        raise HTTPException(403,"Access denied for this role")

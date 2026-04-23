from fastapi import FastAPI, Request, Depends, Form, status, HTTPException, Cookie, Response, UploadFile, File, Query
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta
from fastapi.responses import FileResponse

from sqlalchemy.sql.annotation import Annotated
from sqlalchemy import select, or_, and_, func, case, text
from sqlalchemy.ext.asyncio import AsyncSession
from database import init_db, get_db, Session, SessionDep, SESSIONLOCAL
import models

from pathlib import Path

from fastapi import WebSocket, WebSocketDisconnect
import json
from routers import auth,chat,websocket

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR.parent / "data"

app = FastAPI()

app.include_router(auth.router)
app.include_router(websocket.router)
app.include_router(chat.router)

@app.on_event("startup")
async def on_startup():
    """Инициализация базы данных при запуске приложения"""
    await init_db()

templates = Jinja2Templates(directory="templates")

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def home(request:Request):
	return templates.TemplateResponse("in.html",{"request": request})

@app.get("/home")
async def home(request:Request):
	return "не лезь куда не надо"

@app.get('/favicon.ico', include_in_schema=False)
async def favicon():
    return FileResponse("static/logo.png")
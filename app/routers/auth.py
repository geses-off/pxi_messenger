from fastapi import APIRouter, FastAPI, Request, Depends, Form, status, HTTPException, Cookie, Response, UploadFile, File, Query
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta
from fastapi.responses import FileResponse
from database import SessionDep
from sqlalchemy.sql.annotation import Annotated
from sqlalchemy import select, or_, and_, func, case, text
from sqlalchemy.ext.asyncio import AsyncSession
from database import init_db, get_db, Session, SessionDep, SESSIONLOCAL
import models
from models import UserAuth

router = APIRouter(prefix="/auth", tags=["Авторизация"])

SECRET_KEY = ""
ALGORITHM  = "HS256" #SHA256
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

@router.post("")
async def auth(
    response: Response,
    database: SessionDep, 
    user_data: UserAuth
):
    if not user_data.is_login:
        query = select(models.Users).where(models.Users.username == user_data.username)
        result = await database.execute(query)
        existing_user = result.scalar_one_or_none()
        if existing_user:
            return {"error": "пользователь уже существует"}
        user = models.Users(
            username=user_data.username, 
            password=pwd_context.hash(user_data.password)
        )
        profile = models.Profiles(username=user_data.username,display_name=user_data.username, avatar_url="⭐", bio="Я новый пользователь!", is_online=True)
        database.add(user)
        await database.flush()
        database.add(profile)
        await database.commit()
        return {"status": "успешно зарегистрированы"}

    query = select(models.Users).where(models.Users.username == user_data.username)
    result = await database.execute(query)
    user = result.scalar_one_or_none()
    
    if not user or not pwd_context.verify(user_data.password, user.password):
        return {"error": "Неверный логин или пароль"}

    prof_query = select(models.Profiles).where(models.Profiles.username == user_data.username)
    prof_result = await database.execute(prof_query)
    if not prof_result.scalar_one_or_none():
        new_profile = models.Profiles(
            username=user_data.username,
            display_name=user_data.username,
            avatar_url="⭐", 
            bio="Старый добрый пользователь",
            is_online=True
        )
        database.add(new_profile)
        await database.commit()

    token = jwt.encode({"sub": user_data.username}, SECRET_KEY, algorithm=ALGORITHM)

    response.set_cookie(key="access_token", value=token, httponly=True)
    return {"status": "ok"}

async def get_current_user(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Не авторизован")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Невалидный токен")
        return username
    except jwt.JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Ошибка авторизации")

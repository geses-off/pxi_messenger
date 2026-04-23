from fastapi import APIRouter, FastAPI, Request, Depends, Form, status, HTTPException, Cookie, Response, UploadFile, File, Query
from sqlalchemy.sql.annotation import Annotated
from sqlalchemy import select, or_, and_, func, case, text, delete
from sqlalchemy.ext.asyncio import AsyncSession
from database import init_db, get_db, Session, SessionDep, SESSIONLOCAL
import models
from routers import auth
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse

templates = Jinja2Templates(directory="templates")

router = APIRouter(prefix="",tags=["Работа с чатами и пользователями"])

@router.get("/chat")
async def chat(request: Request, database: SessionDep, username: str = Depends(auth.get_current_user)):
    stmt = (
        select(
            models.ChatMembers.chat_id,
            models.ChatMembers.username
        )
        .join(models.Chats, models.Chats.id == models.ChatMembers.chat_id)
        .where(models.Chats.type == models.ChatType.DIRECT)
        .where(models.ChatMembers.chat_id.in_(
            select(models.ChatMembers.chat_id).where(models.ChatMembers.username == username)
        ))
        .where(models.ChatMembers.username != username)
    )

    result = await database.execute(stmt)
    rows = result.all()
    
    chat_ids = [row[0] for row in rows]
    chat_names = [row[1] for row in rows]

    return templates.TemplateResponse("chat.html", {
        "request": request,
        "name": username, 
        "chats": chat_names,
        "chat_id": chat_ids
    })

@router.get("/messages/by_name/{chat_with}")
async def get_messages_by_name(
    chat_with: str, 
    database: SessionDep,
    current_user: str = Depends(auth.get_current_user)
):
    stmt = (
        select(models.Messages)
        .join(models.Chats, models.Chats.id == models.Messages.chat_id)
        .where(models.Chats.type == models.ChatType.DIRECT)
        .where(
            or_(
                and_(models.Messages.sender_name == current_user, models.Messages.receiver_name == chat_with),
                and_(models.Messages.sender_name == chat_with, models.Messages.receiver_name == current_user)
            )
        )
        .order_by(models.Messages.timestamp.asc())
    )
    result = await database.execute(stmt)
    messages = result.scalars().all()

    return [
        {
            "sender": m.sender_name,
            "text": m.content,
            "time": m.timestamp.strftime("%H:%M"),
            "type": "outgoing" if m.sender_name == current_user else "incoming"
        } for m in messages
    ]


@router.get("/messages/{chat_id}")
async def get_messages(chat_id: int, database: SessionDep, current_user: str = Depends(auth.get_current_user)):
    check_stmt = select(models.ChatMembers).where(
        and_(
            models.ChatMembers.chat_id == chat_id,
            models.ChatMembers.username == current_user
        )
    )
    is_member = await database.execute(check_stmt)
    if not is_member.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Вы не состоите в этом чате")
    stmt = (
        select(models.Messages)
        .where(models.Messages.chat_id == chat_id)
        .order_by(models.Messages.timestamp.asc())
    )
    result = await database.execute(stmt)
    messages = result.scalars().all()

    return [
        {
            "sender": m.sender_name,
            "text": m.content,
            "time": m.timestamp.strftime("%H:%M"),
            "type": "outgoing" if m.sender_name == current_user else "incoming"
        } for m in messages
    ]


@router.get("/search_users")
async def search_users(query: str, database: SessionDep):
    stmt = select(models.Users).where(models.Users.username.ilike(f"%{query}%"))
    result = await database.execute(stmt)
    return [{"username": u.username} for u in result.scalars().all()]

@router.get("/search_chats")
async def search_chats(query:str, type: str, db:SessionDep):
    stmt = select(models.Chats).where(models.Chats.type == models.ChatType(type)).where(models.Chats.name.ilike(f"%{query}%"))
    result = await db.execute(stmt)
    return [{"id": c.id, "name": c.name} for c in result.scalars().all()]


@router.post("/chat")
async def create_group(request:Request, data: models.CreateGroup, db: SessionDep, username = Depends(auth.get_current_user)):
    existing_chat = await db.execute(
        select(models.Chats).where(
            and_(
                models.Chats.name == data.name,
                models.Chats.type == (models.ChatType.GROUP if data.type == 'group' else models.ChatType.CHANNEL)
            )
        )
    )
    if existing_chat.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Группа или канал с таким названием уже существует"
        )

    new_chat = models.Chats(name=data.name, type=models.ChatType.GROUP if data.type == 'group' else models.ChatType.CHANNEL)
    db.add(new_chat)
    await db.flush()

    new_member = models.ChatMembers(chat_id=new_chat.id, username=username)
    db.add(new_member)
    await db.commit()
    chat_data = {"chat_id": new_chat.id, "name": new_chat.name}
    
    return JSONResponse(status_code=status.HTTP_201_CREATED,content=chat_data)

@router.get("/get_chats")
async def get_chats(type: str, db: SessionDep, username: str = Depends(auth.get_current_user)):
    try:
        chat_type_enum = models.ChatType(type)
    except ValueError:
        return []

    query = (
        select(models.Chats.id, models.Chats.name)
        .join(models.ChatMembers, models.ChatMembers.chat_id == models.Chats.id)
        .where(and_(
            models.Chats.type == chat_type_enum,
            models.ChatMembers.username == username
        ))
    )
    
    result = await db.execute(query)
    rows = result.all()

    return [{"id": row[0], "name": row[1]} for row in rows]

@router.delete("/chat/direct/{interlocutor_name}", status_code=204)
async def delete_direct_chat(interlocutor_name: str, db: SessionDep, current_user: str = Depends(auth.get_current_user)):
    stmt = (
        select(models.ChatMembers.chat_id)
        .join(models.Chats, models.Chats.id == models.ChatMembers.chat_id)
        .where(models.Chats.type == models.ChatType.DIRECT)
        .where(models.ChatMembers.username.in_([current_user, interlocutor_name]))
        .group_by(models.ChatMembers.chat_id)
        .having(func.count(models.ChatMembers.chat_id) == 2)
    )
    
    result = await db.execute(stmt)
    chat_id = result.scalar_one_or_none()

    if not chat_id:
        raise HTTPException(status_code=404, detail="Переписка не найдена")
    await db.execute(delete(models.Messages).where(models.Messages.chat_id == chat_id))    
    await db.execute(delete(models.ChatMembers).where(models.ChatMembers.chat_id == chat_id))
    await db.execute(delete(models.Chats).where(models.Chats.id == chat_id))
    
    await db.commit()
    return None

@router.get("/get_profile/{username}",status_code=200)
async def get_profile(username:str, db: SessionDep):
    stmt = select(models.Profiles).where(models.Profiles.username == username)
    result = await db.execute(stmt)
    result = result.scalar_one_or_none()
    if not result : raise HTTPException(status_code=404, detail="Нет такого пользователя")
    result = {
        "display_name": result.display_name,
        "username": result.username,
        "avatar_url": "🤬",
        "bio": result.bio,
        "is_online": result.is_online,
        "last_seen": result.last_seen.isoformat().replace("T"," ").split(".")[0] if result.last_seen else None
    }
    return JSONResponse(status_code=200,content=result)
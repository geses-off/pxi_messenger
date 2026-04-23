from fastapi import APIRouter, FastAPI, Request, Depends, Form, status, HTTPException, Cookie, Response, UploadFile, File, Query
from fastapi import WebSocket, WebSocketDisconnect
import json
import models
from datetime import datetime, timedelta
from database import SESSIONLOCAL
from checker import analyze_availability
import asyncio
from sqlalchemy import select, or_, and_, func, case, text, update
router = APIRouter(prefix="/ws",tags=["Сокеты"])

class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, username: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[username] = websocket

    def disconnect(self, username: str):
        if username in self.active_connections:
            del self.active_connections[username]

    async def send_personal_message(self, message: dict, receiver: str):
        if receiver in self.active_connections:
            await self.active_connections[receiver].send_json(message)

    async def send_broadcast(self, message:dict, sender: str, chat_id: int):
        async with SESSIONLOCAL() as db:
            stmt = (select(models.ChatMembers.username).where(models.ChatMembers.chat_id == chat_id).where(models.ChatMembers.username != sender))
            results = await db.execute(stmt)
            results = results.scalars().all()
            for user in results:
                if user in self.active_connections:
                    await self.active_connections[user].send_json(message)

manager = ConnectionManager()

@router.websocket("/{username}")
async def websocket_endpoint(websocket: WebSocket, username: str):
    await manager.connect(username, websocket)
    async with SESSIONLOCAL() as db:
        await db.execute(
            update(models.Profiles)
            .where(models.Profiles.username == username)
            .values(is_online=True)
        )
        await db.commit()
    try:
        while True:
            data = await websocket.receive_json()
            receiver = data.get("receiver")
            text = data.get("text")
            chat_id = data.get("chat_id")
            if(chat_id):
                async with SESSIONLOCAL() as db:
                    new_msg = models.Messages(
                        chat_id=chat_id,
                        sender_name=username,
                        content=text
                    )
                    db.add(new_msg)

                    member_stmt = select(models.ChatMembers).where(
                        and_(
                            models.ChatMembers.chat_id == chat_id,
                            models.ChatMembers.username == username
                        )
                    )
                    member_check = await db.execute(member_stmt)

                    if not member_check.scalar_one_or_none():
                        new_member = models.ChatMembers(
                            chat_id=chat_id,
                            username=username
                        )
                        db.add(new_member)
                    await db.commit()
                    await manager.send_broadcast({
                    "chat_id": chat_id,
                    "sender": username,
                    "text": text,
                    "time": datetime.now().strftime("%H:%M")
                },username,chat_id)

            else:
                async with SESSIONLOCAL() as db:
                    stmt = (
                        select(models.ChatMembers.chat_id)
                        .join(models.Chats, models.Chats.id == models.ChatMembers.chat_id)
                        .where(models.Chats.type == models.ChatType.DIRECT)
                        .where(models.ChatMembers.username.in_([username, receiver]))
                        .group_by(models.ChatMembers.chat_id)
                        .having(func.count(models.ChatMembers.username) == 2)
                    )
                    result = await db.execute(stmt)
                    chat_id = result.scalar()

                    if not chat_id:
                        new_chat = models.Chats(type=models.ChatType.DIRECT)
                        db.add(new_chat)
                        await db.flush()
                    
                        db.add_all([
                            models.ChatMembers(chat_id=new_chat.id, username=username),
                            models.ChatMembers(chat_id=new_chat.id, username=receiver)
                        ])
                        chat_id = new_chat.id

                    new_msg = models.Messages(
                        chat_id=chat_id,
                        sender_name=username,
                        receiver_name=receiver,
                        content=text
                    )
                    db.add(new_msg)
                    await db.commit()
                if receiver == "URL_checker🌐":
                    # Запускаем проверку в ФОНЕ, чтобы чат не "висел" 30 секунд
                    asyncio.create_task(handle_bot_logic(username, text,chat_id))
            
                await manager.send_personal_message({
                    "chat_id": chat_id,
                    "sender": username,
                    "text": text,
                    "time": datetime.now().strftime("%H:%M")
                }, receiver)
    except WebSocketDisconnect:
        async with SESSIONLOCAL() as db:
            await db.execute(
                update(models.Profiles)
                .where(models.Profiles.username == username)
                .values(is_online=False, last_seen=models.get_moscow_now())
            )
            await db.commit()
        manager.disconnect(username)

async def handle_bot_logic(username: str, url: str,chat_id: int):
    result = await analyze_availability(url)
    color_emoji = "✅" if result.status_label == "Доступен" else "❌"
    if result.status_label == "Нас заблокировали": color_emoji = "⚠️"

    answer = (
        f"{color_emoji} <b>{result.url}</b><br>"
        f"🌐 <b>IP:</b> <code>{result.ip or 'N/A'}</code><br>"
        f"📊 <b>Статус:</b> {result.status_label}<br>"
        f"⏱ <b>Задержка:</b> {result.latency_ms:.1f}ms<br>"
        f"📝 <b>Детали:</b> {result.detail or '—'}"
        )
    
    async with SESSIONLOCAL() as db:
        bot_msg = models.Messages(
            chat_id=chat_id,
            sender_name="URL_checker🌐",
            receiver_name=username,
            content=answer
        )
        db.add(bot_msg)
        await db.commit()

    await manager.send_personal_message({
        "chat_id": chat_id,
        "sender": "URL_checker🌐",
        "text": answer,
        "time": datetime.now().strftime("%H:%M")
    }, username)
from sqlalchemy import Column, Integer, Boolean, Text, DateTime, String, Enum, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import DateTime
from datetime import datetime, timedelta, timezone
from tokenize import String
import enum
from pydantic import BaseModel, Field

Base = declarative_base()

def get_moscow_now():
    # Берем UTC и принудительно добавляем 3 часа, делая объект "naive"
    return datetime.utcnow() + timedelta(hours=3)

class Users(Base):
	__tablename__ = "users"
	username = Column(Text, primary_key=True)
	password = Column(Text)

class Messages(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True, autoincrement=True)
    chat_id = Column(Integer, ForeignKey("chats.id"), index=True) 
    sender_name = Column(Text, ForeignKey("users.username"))
    receiver_name = Column(Text, nullable=True) # Для лички
    content = Column(Text)
    is_read = Column(Boolean, default=False)
    timestamp = Column(DateTime, default=get_moscow_now, index=True)

class ChatType(enum.Enum):
    DIRECT = "direct"
    GROUP = "group"
    CHANNEL = "channel"

class Profiles(Base):
    __tablename__ = "profiles"
    username = Column(Text, ForeignKey("users.username"), primary_key=True)
    display_name = Column(Text)
    avatar_url = Column(Text)
    bio = Column(Text)
    is_online = Column(Boolean, default=False)
    last_seen = Column(DateTime, default=get_moscow_now)

class Chats(Base):
    __tablename__ = "chats"
    id = Column(Integer, primary_key=True, autoincrement=True)
    type = Column(Enum(ChatType), default=ChatType.DIRECT)
    name = Column(Text, nullable=True)
    created_at = Column(DateTime, default=get_moscow_now)

class ChatMembers(Base):
    __tablename__ = "chat_members"
    chat_id = Column(Integer, ForeignKey("chats.id"), primary_key=True)
    username = Column(Text, ForeignKey("users.username"), primary_key=True)
    joined_at = Column(DateTime, default=get_moscow_now)
    __table_args__ = (
        Index('idx_chat_members_user_chat', 'username', 'chat_id'),
    )

class GameSessions(Base):
    __tablename__ = "game_sessions"
    chat_id = Column(Integer, ForeignKey("chats.id"), primary_key=True)
    state = Column(Text)  # Тут будет JSON: колода, карты игроков, чей ход, козырь
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=get_moscow_now)

#pydantic-models

class UserAuth(BaseModel):
    username: str = Field(...)
    password: str = Field(...)
    is_login: bool

class CheckResult(BaseModel):
    url: str
    ip: str | None = None
    port_open: bool = False
    status_code: int | None = None
    latency_ms: float = 0.0
    status_label: str 
    detail: str

class CreateGroup(BaseModel):
    name: str
    type: str
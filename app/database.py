import os
from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import OperationalError
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from models import Base

DB_URL = os.getenv("DATABASE_URL")

ENGINE = create_async_engine(DB_URL,echo=True)

SESSIONLOCAL = sessionmaker(
	autocommit=False,
	expire_on_commit=False,
	autoflush=False,
	bind=ENGINE,
	class_=AsyncSession)

async def init_db():
    async with ENGINE.begin() as conn:
        #await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

async def get_db() -> AsyncSession:
    async with SESSIONLOCAL() as database:
        yield database

SessionDep = Annotated[AsyncSession, Depends(get_db)]

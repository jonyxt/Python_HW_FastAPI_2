# app/lifespan.py
from contextlib import asynccontextmanager
from fastapi import FastAPI

from services import init_roles
from database import engine, Base, AsyncSessionLocal


@asynccontextmanager
async def lifespan(app: FastAPI):
    print('Starting up...')
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as session:
        await init_roles(session)
    yield
    print('Shutting down...')
    await engine.dispose()
# app/auth.py
import bcrypt
import uuid
import datetime

from typing import Annotated
from dependencies import get_db_session
from models import (Right, Role, User,
                    Advertisement, user_role_relation,
                    role_right_relation, Token)
from fastapi import Header, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from config import config
from sqlalchemy.sql import func

SessionDep = Annotated[AsyncSession, Depends(get_db_session)]

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode(), salt)
    return hashed.decode()

def check_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed_password.encode())

async def check_token(
        session: AsyncSession,
        token: uuid.UUID,
) -> Token:
    expire_threshold = func.now() - datetime.timedelta(seconds=config.TOKEN_TTL)
    query = select(Token).where(
        Token.token == token,
        Token.creation_time >= expire_threshold
    )
    token_obj = await session.scalar(query)
    if token_obj is None:
        raise HTTPException(status_code=401, detail='Invalid or expired token')
    return token_obj

async def get_current_user_by_token(
        session: AsyncSession,
        token_obj: Token
) -> User:
    query = select(User).where(User.id == token_obj.user_id)
    user = await session.scalar(query)

    if user is None:
        raise HTTPException(status_code=401, detail='User not found')

    return user

async def get_current_user(
        session: SessionDep,
        token: uuid.UUID = Header(..., alias='x-token'),
) -> User:
    token_obj = await check_token(session, token)
    return await get_current_user_by_token(session, token_obj)

async def get_current_user_optional(
        session: SessionDep,
        token: uuid.UUID | None = Header(default=None, alias='x-token'),
) -> User | None:
    if token is None:
        return None

    token_obj = await check_token(session, token)
    return await get_current_user_by_token(session, token_obj)

async def check_object_access(
        session: AsyncSession,
        user: User,
        orm_object,
        need_read: bool = False,
        need_write: bool = False
) -> bool:
    model_class = orm_object if isinstance(orm_object, type) else orm_object.__class__
    model_name = model_class.__name__
    where_args = [
        User.id == user.id,
        Right.model == model_name
    ]
    if need_read:
        where_args.append(Right.read == True)
    if need_write:
        where_args.append(Right.write == True)
    if not isinstance(orm_object, type) and hasattr(orm_object, 'user_id'):
        if orm_object.user_id != user.id:
            where_args.append(Right.only_own == False)
    query = (
        select(func.count())
        .select_from(User)
        .join(user_role_relation, User.id == user_role_relation.c.user_id)
        .join(Role, user_role_relation.c.role_id == Role.id)
        .join(role_right_relation, Role.id == role_right_relation.c.role_id)
        .join(Right, role_right_relation.c.right_id == Right.id)
        .where(*where_args)
    )
    result = await session.execute(query)
    count = result.scalar()
    return count > 0
# app/services.py
from asyncpg.exceptions import UniqueViolationError
from fastapi import HTTPException, status
from datetime import date
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from auth import check_password, hash_password
import models
import schemas


async def add_item(
        session: AsyncSession,
        adv_data: schemas.CreateAdvRequest,
        current_user: models.User,
) -> models.Advertisement:
    new_adv = models.Advertisement(
        title=adv_data.title,
        description=adv_data.description,
        price=adv_data.price,
        owner_id=current_user.id,
    )

    session.add(new_adv)

    try:
        await session.commit()
        await session.refresh(new_adv)
        return new_adv
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Could not create advertisement'
        )

def check_advertisement_access(
        current_user: models.User,
        advertisement: models.Advertisement,
):
    if is_admin(current_user):
        return

    if advertisement.owner_id == current_user.id:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail='Not enough permissions'
    )

async def get_item(
        session: AsyncSession,
        orm_model: type[models.Advertisement],
        adv_id: int
) -> models.Advertisement:
    stmt = select(orm_model).where(orm_model.id == adv_id)
    result = await session.execute(stmt)
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{orm_model.__name__} with id {adv_id} not found"
        )
    return item

async def search_items(
        session: AsyncSession,
        orm_model: type[models.Advertisement],
        title: str | None = None,
        description: str | None = None,
        price: int | None = None,
        owner_id: int | None = None,
        created_at: date | None = None,
) -> list[models.Advertisement]:
    stmt = select(orm_model)

    if title is not None:
        stmt = stmt.where(orm_model.title.ilike(f"%{title}%"))
    if description is not None:
        stmt = stmt.where(orm_model.description.ilike(f"%{description}%"))
    if price is not None:
        stmt = stmt.where(orm_model.price == price)
    if owner_id is not None:
        stmt = stmt.where(orm_model.owner_id == owner_id)
    if created_at is not None:
        stmt = stmt.where(func.date(orm_model.created_at) == created_at)
    result = await session.execute(stmt)
    items = result.scalars().unique().all()
    return list(items)

async def update_item(
        session: AsyncSession,
        adv_id: int,
        update_data: schemas.UpdateAdvRequest,
        current_user: models.User,
) -> models.Advertisement:
    item = await get_item(session, models.Advertisement, adv_id)

    check_advertisement_access(current_user, item)

    update_dict = update_data.model_dump(exclude_unset=True)

    for key, value in update_dict.items():
        setattr(item, key, value)

    await session.commit()
    await session.refresh(item)
    return item


async def delete_item(
        session: AsyncSession,
        adv_id: int,
        current_user: models.User,
) -> None:
    item = await get_item(session, models.Advertisement, adv_id)

    check_advertisement_access(current_user, item)

    await session.delete(item)
    await session.commit()

async def login_user(
        session: AsyncSession,
        orm_model: type[models.User],
        login_data: schemas.LoginRequest,
):
    query = select(orm_model).where(orm_model.name == login_data.username)
    user = await session.scalar(query)
    if user is None:
        raise HTTPException(status_code=401, detail='Incorrect username or password')
    if not check_password(login_data.password, user.password):
        raise HTTPException(status_code=401, detail='Incorrect username or password')
    new_token = models.Token(user=user)
    session.add(new_token)
    await session.commit()
    await session.refresh(new_token)
    return new_token

async def get_role_by_name(
        session: AsyncSession,
        role_name: str
) -> models.Role:
    query = select(models.Role).where(models.Role.name == role_name)
    role = await session.scalar(query)

    if role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'Role {role_name} does not exist'
        )

    return role

async def create_new_user(
        session: AsyncSession,
        user_data: schemas.CreateUserRequest,
        current_user: models.User | None = None,
) -> models.User:
    if user_data.role not in ('user', 'admin'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Role must be user or admin'
        )

    if user_data.role == 'admin':
        users_count_query = select(func.count()).select_from(models.User)
        users_count = await session.scalar(users_count_query)

        is_first_user = users_count == 0

        if not is_first_user:
            if current_user is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail='Only admin can create admin users'
                )

            if not is_admin(current_user):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail='Only admin can create admin users'
                )

    role = await get_role_by_name(session, user_data.role)

    hashed_password = hash_password(user_data.password)

    new_user = models.User(
        name=user_data.username,
        password=hashed_password,
        roles=[role]
    )

    session.add(new_user)

    try:
        await session.commit()
        await session.refresh(new_user)
        return new_user
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='User with this username already exists'
        )

async def search_users(
        session: AsyncSession,
) -> list[models.User]:
    query = select(models.User)
    result = await session.execute(query)
    users = result.scalars().unique().all()
    return list(users)

def is_admin(user: models.User) -> bool:
    return 'admin' in [role.name for role in user.roles]

def check_user_access(
        current_user: models.User,
        target_user_id: int,
):
    if is_admin(current_user):
        return

    if current_user.id == target_user_id:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail='Not enough permissions'
    )

async def update_user(
        session: AsyncSession,
        user_id: int,
        update_data: schemas.UpdateUserRequest,
        current_user: models.User,
) -> models.User:
    check_user_access(current_user, user_id)

    user = await get_item(session, models.User, user_id)

    update_dict = update_data.model_dump(exclude_unset=True)

    if 'role' in update_dict:
        if not is_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail='Only admin can change user role'
            )

        role_name = update_dict.pop('role')

        if role_name not in ('user', 'admin'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='Role must be user or admin'
            )

        role = await get_role_by_name(session, role_name)
        user.roles = [role]

    if 'username' in update_dict:
        user.name = update_dict['username']

    if 'password' in update_dict:
        user.password = hash_password(update_dict['password'])

    try:
        await session.commit()
        await session.refresh(user)
        return user
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='User with this username already exists'
        )

async def delete_user(
        session: AsyncSession,
        user_id: int,
        current_user: models.User,
) -> None:
    check_user_access(current_user, user_id)

    user = await get_item(session, models.User, user_id)

    await session.delete(user)
    await session.commit()

async def init_roles(
        session: AsyncSession,
) -> None:
    query = select(models.Role)
    result = await session.execute(query)
    existing_roles = result.scalars().unique().all()

    existing_role_names = {role.name for role in existing_roles}

    roles_to_create = []

    if 'user' not in existing_role_names:
        roles_to_create.append(models.Role(name='user'))

    if 'admin' not in existing_role_names:
        roles_to_create.append(models.Role(name='admin'))

    if roles_to_create:
        session.add_all(roles_to_create)
        await session.commit()
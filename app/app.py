# app/app.py
from fastapi import FastAPI, Depends, Query
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date

from lifespan import lifespan
from dependencies import get_db_session
from auth import get_current_user, get_current_user_optional
import models, schemas, services


app = FastAPI(
    title='FastAPI_2',
    description='Сервис объявлений купли/продажи',
    version='0.1.1',
    lifespan=lifespan
)

SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUserDep = Annotated[models.User, Depends(get_current_user)]
OptionalUserDep = Annotated[models.User | None, Depends(get_current_user_optional)]

@app.post('/login', response_model=schemas.LoginResponse)
async def login(
        login_data: schemas.LoginRequest,
        session: SessionDep
):
    new_token = await services.login_user(session, models.User, login_data)
    return schemas.LoginResponse(id=new_token.id, token=new_token.token)

@app.post('/user', response_model=schemas.CreateUserResponse)
async def create_user(
        user_data: schemas.CreateUserRequest,
        session: SessionDep,
        current_user: OptionalUserDep,
):
    new_user = await services.create_new_user(
        session=session,
        user_data=user_data,
        current_user=current_user
    )
    return schemas.CreateUserResponse(id=new_user.id)

@app.get('/user/{user_id}', response_model=schemas.GetUserResponse)
async def get_user(
        user_id: int,
        session: SessionDep,
):
    user = await services.get_item(session, models.User, user_id)
    return schemas.GetUserResponse(**user.to_dict())

@app.get('/user', response_model=list[schemas.GetUserResponse])
async def get_users(
        session: SessionDep,
        current_user: CurrentUserDep,
):
    if 'admin' not in [role.name for role in current_user.roles]:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Only admin can get users list'
        )

    users = await services.search_users(session)
    return [schemas.GetUserResponse(**user.to_dict()) for user in users]

@app.post("/advertisement", response_model=schemas.CreateAdvResponse, summary="Создать новое объявление")
async def create_adv(
        adv_data: schemas.CreateAdvRequest,
        session: SessionDep,
        current_user: CurrentUserDep,
):
    new_adv = await services.add_item(
        session=session,
        adv_data=adv_data,
        current_user=current_user,
    )
    return schemas.CreateAdvResponse(id=new_adv.id)

@app.get(
    "/advertisement",
    response_model=list[schemas.GetAdvResponse],
    summary="Поиск объявлений по полям",
)
async def search_adv(
        session: SessionDep,
        title: str | None = Query(default=None),
        description: str | None = Query(default=None),
        price: int | None = Query(default=None),
        owner_id: int | None = Query(default=None),
        created_at: date | None = Query(default=None),
):
    advs = await services.search_items(
        session=session,
        orm_model=models.Advertisement,
        title=title,
        description=description,
        price=price,
        owner_id=owner_id,
        created_at=created_at,
    )

    return [schemas.GetAdvResponse(**adv.to_dict()) for adv in advs]

@app.get("/advertisement/{advertisement_id}",
         response_model=schemas.GetAdvResponse,
         summary="Получить объявление по ID"
         )
async def get_adv(
        advertisement_id: int,
        session: SessionDep
):
    adv = await services.get_item(session, models.Advertisement, advertisement_id)
    # Преобразуем ORM-модель в словарь и затем в Pydantic-схему
    return schemas.GetAdvResponse(**adv.to_dict())

@app.patch("/advertisement/{advertisement_id}", response_model=schemas.UpdateAdvResponse, summary="Обновить объявление")
async def update_adv(
        advertisement_id: int,
        update_data: schemas.UpdateAdvRequest,
        session: SessionDep,
        current_user: CurrentUserDep,
):
    updated_adv = await services.update_item(
        session=session,
        adv_id=advertisement_id,
        update_data=update_data,
        current_user=current_user,
    )
    return schemas.UpdateAdvResponse(**updated_adv.to_dict())

@app.patch('/user/{user_id}', response_model=schemas.UpdateUserResponse)
async def update_user(
        user_id: int,
        update_data: schemas.UpdateUserRequest,
        session: SessionDep,
        current_user: CurrentUserDep,
):
    user = await services.update_user(
        session=session,
        user_id=user_id,
        update_data=update_data,
        current_user=current_user
    )
    return schemas.UpdateUserResponse(**user.to_dict())

@app.delete("/advertisement/{advertisement_id}", response_model=schemas.OKResponse, summary="Удалить объявление")
async def delete_adv(
        advertisement_id: int,
        session: SessionDep,
        current_user: CurrentUserDep,
):
    await services.delete_item(
        session=session,
        adv_id=advertisement_id,
        current_user=current_user,
    )
    return schemas.OKResponse()

@app.delete('/user/{user_id}', response_model=schemas.OKResponse)
async def delete_user(
        user_id: int,
        session: SessionDep,
        current_user: CurrentUserDep,
):
    await services.delete_user(
        session=session,
        user_id=user_id,
        current_user=current_user
    )
    return schemas.OKResponse()
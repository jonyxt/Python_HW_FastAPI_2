# app/schemas.py
from pydantic import BaseModel
from uuid import UUID


class CreateAdvRequest(BaseModel):
    title: str
    description: str
    price: int

class CreateAdvResponse(BaseModel):
    id: int

class GetAdvResponse(BaseModel):
    id: int
    title: str
    description: str
    price: int
    owner_id: int
    created_at: str

class UpdateAdvRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    price: int | None = None

class UpdateAdvResponse(BaseModel):
    id: int
    title: str
    description: str
    price: int
    owner_id: int
    created_at: str

class OKResponse(BaseModel):
    status: str = 'ok'

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    id: int
    token: UUID

    class Config:
        from_attributes = True

class RegRequest(BaseModel):
    username: str
    password: str

class RegResponse(BaseModel):
    id: int

class CreateUserRequest(BaseModel):
    username: str
    password: str
    role: str = 'user'

class CreateUserResponse(BaseModel):
    id: int

class GetUserResponse(BaseModel):
    id: int
    username: str
    role: str

class UpdateUserRequest(BaseModel):
    username: str | None = None
    password: str | None = None
    role: str | None = None

class UpdateUserResponse(BaseModel):
    id: int
    username: str
    role: str
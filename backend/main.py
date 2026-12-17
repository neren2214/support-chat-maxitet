import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated, Iterator

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import ChatSession, Message, User

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./support.db")
engine = create_engine(DATABASE_URL)
secret = os.getenv("CHAT_JWT_SECRET") or secrets.token_urlsafe(48)
passwords = PasswordHash.recommended()
bearer = HTTPBearer()
app = FastAPI(title="Support Chat API")
logger = logging.getLogger("uvicorn.error")

Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Credentials(BaseModel):
    username: Username
    password: Password


class Token(BaseModel):
    access_token: str


class SessionInfo(BaseModel):
    id: int


class ChatInput(BaseModel):
    session_id: int
    message: Question


class ChatReply(BaseModel):
    reply: str


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    sender: str
    text: str
    created_at: str


def database() -> Iterator[Session]:
    with Session(engine) as db:
        yield db


Db = Annotated[Session, Depends(database)]


def identity(credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> int:
    try:
        return int(jwt.decode(credentials.credentials, secret, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Недействительный токен") from None


Owner = Annotated[int, Depends(identity)]


def owned_session(db: Session, session_id: int, owner: int) -> ChatSession:
    chat = db.get(ChatSession, session_id)
    if chat is None or chat.owner != owner:
        raise HTTPException(404, "Диалог не найден")
    return chat


def reply_to(message: str) -> str:
    topics = {
        "парол": "На странице входа нажмите «Забыли пароль?».",
        "достав": "Номер отслеживания доступен в деталях заказа.",
        "возврат": "Откройте заказ и выберите «Оформить возврат».",
        "оплат": "Проверьте статус платежа в деталях заказа.",
    }
    for keyword, response in topics.items():
        if keyword in message.lower():
            return response
    return "Уточните тему вопроса. Я могу подсказать про вход, доставку, оплату и возврат."


@app.middleware("http")
async def log_request(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Ошибка %s %s", request.method, request.url.path)
        raise
    logger.info("%s %s %s", request.method, request.url.path, response.status_code)
    return response


@app.post("/auth/register", status_code=201, response_model=SessionInfo)
async def register(data: Credentials, db: Db) -> SessionInfo:
    user = User(username=data.username, password_hash=passwords.hash(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Имя уже занято") from None
    return SessionInfo(id=user.id)


@app.post("/auth/login", response_model=Token)
async def login(data: Credentials, db: Db) -> Token:
    user = db.scalar(select(User).where(User.username == data.username))
    if user is None or not passwords.verify(data.password, user.password_hash):
        raise HTTPException(401, "Неверные данные для входа")
    expires = datetime.now(timezone.utc) + timedelta(hours=2)
    return Token(access_token=jwt.encode({"sub": str(user.id), "exp": expires}, secret, algorithm="HS256"))


@app.post("/chat/session", status_code=201, response_model=SessionInfo)
async def session(db: Db, owner: Owner) -> SessionInfo:
    chat = ChatSession(owner=owner)
    db.add(chat)
    db.commit()
    return SessionInfo(id=chat.id)


@app.post("/chat/message", response_model=ChatReply)
async def message(data: ChatInput, db: Db, owner: Owner) -> ChatReply:
    chat = owned_session(db, data.session_id, owner)
    response = reply_to(data.message)
    db.add_all([
        Message(session_id=chat.id, sender="user", text=data.message),
        Message(session_id=chat.id, sender="bot", text=response),
    ])
    db.commit()
    return ChatReply(reply=response)


@app.get("/chat/history/{session_id}", response_model=list[HistoryItem])
async def history(session_id: int, db: Db, owner: Owner) -> list[Message]:
    chat = owned_session(db, session_id, owner)
    return list(db.scalars(select(Message).where(Message.session_id == chat.id).order_by(Message.id)))

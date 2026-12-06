"""SQLite + SQLAlchemy 2.0。数据库地址支持 PostgreSQL 连接串，换库只改 .env。"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import BACKEND_ROOT, settings


class Base(DeclarativeBase):
    pass


def _resolve_url(url: str) -> str:
    """把 sqlite 相对路径固定到 backend 目录，避免启动目录不同导致建出两个库。"""
    prefix = "sqlite:///"
    if url.startswith(prefix) and not url.startswith("sqlite:////"):
        raw = url[len(prefix):]
        p = Path(raw)
        if not p.is_absolute():
            p = BACKEND_ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return prefix + p.as_posix()
    return url


DATABASE_URL = _resolve_url(settings.database_url)
_is_sqlite = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    pool_pre_ping=True,
)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_conn, _):        # SQLite 默认不启用外键
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    from app.models import orm  # noqa: F401  确保模型已注册
    Base.metadata.create_all(engine)
    # 兼容 P1 之前的本地 SQLite 库：create_all 不会给旧表补列。
    if _is_sqlite:
        columns = {column["name"] for column in inspect(engine).get_columns("conversations")}
        if "owner_id" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE conversations ADD COLUMN owner_id INTEGER"))
                connection.execute(
                    text("CREATE INDEX IF NOT EXISTS ix_conversations_owner_id ON conversations (owner_id)")
                )


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

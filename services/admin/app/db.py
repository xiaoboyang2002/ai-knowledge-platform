from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def _ensure_sqlite_dir(url: str) -> None:
    if not url.startswith("sqlite:///"):
        return
    path = url.removeprefix("sqlite:///")
    if not path or path == ":memory:":
        return
    Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.database_url)

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # 导入模型后再 create_all，确保所有表都注册到 metadata。
    from app import models  # noqa: F401

    if not settings.database_url.startswith("sqlite"):
        # PostgreSQL 由 Alembic 管理结构；启动时明确检查迁移是否已执行，
        # 避免服务在空库上启动后到第一个请求才报错。
        if not inspect(engine).has_table("alembic_version"):
            raise RuntimeError("数据库尚未迁移：请先运行 alembic upgrade head")
        return

    Base.metadata.create_all(bind=engine)
    # 兼容 P2 之前的本地 SQLite 库：create_all 不会给旧 documents 表补列。
    columns = {column["name"] for column in inspect(engine).get_columns("documents")}
    additions = {
        "version": "ALTER TABLE documents ADD COLUMN version INTEGER NOT NULL DEFAULT 1",
        "index_status": (
            "ALTER TABLE documents ADD COLUMN index_status VARCHAR(20) "
            "NOT NULL DEFAULT 'not_indexed'"
        ),
        "indexed_at": "ALTER TABLE documents ADD COLUMN indexed_at DATETIME",
        "index_error": "ALTER TABLE documents ADD COLUMN index_error TEXT",
    }
    with engine.begin() as connection:
        for name, ddl in additions.items():
            if name not in columns:
                connection.execute(text(ddl))
        connection.execute(
            text("CREATE INDEX IF NOT EXISTS ix_documents_index_status ON documents (index_status)")
        )

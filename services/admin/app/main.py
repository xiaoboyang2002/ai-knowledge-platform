from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.cache import cache
from app.db import init_db
from app.errors import AppError
from app.routers import auth, documents, health, permissions, roles, users
from app.schemas import MetaOut


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    # 老版本的文档缓存没有 P2 字段，启动时清一次，避免响应校验失败。
    cache.delete_prefix("documents:")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="FastAPI + RBAC 后端业务系统：用户/角色/权限、文档管理、Redis 缓存。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(permissions.router)
app.include_router(documents.router)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/", tags=["system"], summary="服务入口")
def root():
    return {
        "service": settings.app_name,
        "version": settings.version,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/meta", response_model=MetaOut, tags=["system"], summary="服务元信息")
def meta():
    return MetaOut(
        app=settings.app_name,
        version=settings.version,
        docs="/docs",
        openapi="/openapi.json",
    )

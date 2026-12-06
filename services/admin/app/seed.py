from __future__ import annotations

from sqlalchemy import func, select

from app.config import settings
from app.db import SessionLocal, init_db
from app.models import Document, Permission, Role, User
from app.security import hash_password

PERMISSIONS = [
    ("chat:use", "使用聊天", "登录后调用聊天与知识库问答"),
    ("user:read", "查看用户", "读取用户列表与详情"),
    ("user:write", "管理用户", "新建、修改、删除用户"),
    ("role:read", "查看角色", "读取角色与权限"),
    ("role:write", "管理角色", "新建、修改、删除角色与权限"),
    ("document:read", "查看文档", "读取文档列表与详情"),
    ("document:write", "管理文档", "新建、修改、删除文档"),
]

ROLE_DEFS = {
    "admin": [code for code, _, _ in PERMISSIONS],
    "editor": ["chat:use", "document:read", "document:write"],
    "viewer": ["chat:use", "document:read"],
}

DEMO_USERS = [
    ("editor", "editor123", "editor@example.com", "内容编辑", "editor"),
    ("viewer", "viewer123", "viewer@example.com", "只读访客", "viewer"),
]

CATEGORIES = ["guide", "api", "ops", "security"]


def _get_or_create_permission(db, code: str, name: str, description: str) -> Permission:
    permission = db.scalar(select(Permission).where(Permission.code == code))
    if permission is None:
        permission = Permission(code=code, name=name, description=description)
        db.add(permission)
        db.flush()
    return permission


def _get_or_create_role(db, name: str, permissions: list[Permission]) -> Role:
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        role = Role(name=name, permissions=permissions)
        db.add(role)
        db.flush()
    else:
        role.permissions = permissions
    return role


def _get_or_create_user(
    db,
    username: str,
    password: str,
    email: str,
    full_name: str,
    role: Role,
    is_superuser: bool = False,
) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            is_active=True,
            is_superuser=is_superuser,
            roles=[role],
        )
        db.add(user)
        db.flush()
    return user


def _seed_documents(db, owner: User) -> None:
    total = db.scalar(select(func.count()).select_from(Document)) or 0
    if total:
        return
    for index in range(1, 31):
        category = CATEGORIES[(index - 1) % len(CATEGORIES)]
        status = "published" if index % 3 else "draft"
        title = f"{category.upper()} 文档 {index:02d}：知识库运营示例"
        content = (
            f"这是第 {index} 篇演示文档，分类为 {category}，状态为 {status}。\n\n"
            f"文档用于验证 RBAC 文档管理的分页、搜索、过滤与 Redis 缓存失效。"
            f"关键词：文档 {index}、{category}、FastAPI、RBAC、缓存。"
        )
        db.add(
            Document(
                title=title,
                content=content,
                category=category,
                status=status,
                owner_id=owner.id,
            )
        )
    db.flush()


def seed() -> None:
    init_db()
    with SessionLocal() as db:
        permissions = {
            code: _get_or_create_permission(db, code, name, description)
            for code, name, description in PERMISSIONS
        }
        roles = {
            name: _get_or_create_role(db, name, [permissions[code] for code in codes])
            for name, codes in ROLE_DEFS.items()
        }

        admin = _get_or_create_user(
            db,
            settings.seed_admin_username,
            settings.seed_admin_password,
            settings.seed_admin_email,
            "系统管理员",
            roles["admin"],
            is_superuser=True,
        )
        for username, password, email, full_name, role_name in DEMO_USERS:
            _get_or_create_user(db, username, password, email, full_name, roles[role_name])

        _seed_documents(db, admin)
        db.commit()

    print("Seed 完成。")
    print(f"  admin  / {settings.seed_admin_password}  (superuser)")
    for username, password, _, _, _ in DEMO_USERS:
        print(f"  {username} / {password}")


if __name__ == "__main__":
    seed()

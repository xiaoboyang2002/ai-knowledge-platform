from __future__ import annotations

import json
import threading
import time
from typing import Any

import redis

from app.config import settings


class Cache:
    """Redis 优先；Redis 不可用时自动退回进程内 TTL 缓存。

    这样本地没装 Redis 也能跑，Docker Compose 里则自动使用 Redis。
    """

    def __init__(self) -> None:
        self._memory: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()
        self._redis: redis.Redis | None = None
        self.backend = "memory"

        if settings.cache_enabled and settings.redis_url:
            try:
                client = redis.Redis.from_url(
                    settings.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=0.5,
                    socket_timeout=0.5,
                )
                client.ping()
                self._redis = client
                self.backend = "redis"
            except Exception:
                self._redis = None

    def get(self, key: str) -> str | None:
        if self._redis is not None:
            try:
                return self._redis.get(key)
            except Exception:
                self._redis = None
                self.backend = "memory"
        with self._lock:
            item = self._memory.get(key)
            if item is None:
                return None
            expires_at, value = item
            if expires_at < time.time():
                self._memory.pop(key, None)
                return None
            return value

    def set(self, key: str, value: str, ttl: int | None = None) -> None:
        ttl = ttl or settings.cache_ttl
        if self._redis is not None:
            try:
                self._redis.set(key, value, ex=ttl)
                return
            except Exception:
                self._redis = None
                self.backend = "memory"
        with self._lock:
            self._memory[key] = (time.time() + ttl, value)

    def get_json(self, key: str) -> Any | None:
        raw = self.get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    def set_json(self, key: str, value: Any, ttl: int | None = None) -> None:
        self.set(key, json.dumps(value, ensure_ascii=False, default=str), ttl=ttl)

    def delete_prefix(self, prefix: str) -> None:
        if self._redis is not None:
            try:
                keys = list(self._redis.scan_iter(match=f"{prefix}*", count=100))
                if keys:
                    self._redis.delete(*keys)
                return
            except Exception:
                self._redis = None
                self.backend = "memory"
        with self._lock:
            for key in [k for k in self._memory if k.startswith(prefix)]:
                self._memory.pop(key, None)

    def clear(self) -> None:
        if self._redis is not None:
            try:
                self._redis.flushdb()
            except Exception:
                self._redis = None
                self.backend = "memory"
        with self._lock:
            self._memory.clear()

    def status(self) -> str:
        return self.backend


cache = Cache()

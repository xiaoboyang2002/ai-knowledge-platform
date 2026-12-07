#!/bin/sh
set -eu

# POSTGRES_DB 会自动创建；这里再建 chat 独立库。
if [ -n "${POSTGRES_CHAT_DB:-}" ]; then
  createdb --username "$POSTGRES_USER" "$POSTGRES_CHAT_DB" || true
fi

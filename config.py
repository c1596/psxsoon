"""Конфигурация PSX Bot v1.0 (читает .env и переменные окружения bothost.ru)."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent

BOT_TOKEN: str = (os.getenv("BOT_TOKEN") or "").strip()

_raw_owner = (os.getenv("OWNER_ID") or "0").strip()
OWNER_ID: int = int(_raw_owner) if _raw_owner.isdigit() else 0

DB_PATH: str = (os.getenv("DB_PATH") or str(BASE_DIR / "psx_game.db")).strip()

# Использовать нативные таблицы и кнопки внутри сообщения (Telegram Bot API 10.3+)
# При ошибке API или неподдерживаемом прокси rich_ui автоматически переключится на обычный HTML.
USE_RICH_MESSAGES: bool = (os.getenv("USE_RICH_MESSAGES", "1").strip().lower() not in ("0", "false", "no"))

BOT_VERSION = "v1.0"
WORLD_TITLE = "Spawn World"
AFK_MAX_MINUTES = 15
RANK_REWARD_COOLDOWN_SEC = 6 * 3600
MAGMA_CHEST_MAX_HP = 25_000_000

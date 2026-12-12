"""Асинхронная SQLite-база данных (aiosqlite) для PSX Bot v1.0."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import aiosqlite

import config
from data_spawn import BIOME_ORDER, PETS

DEFAULT_SETTINGS: Dict[str, str] = {
    "visits": "0",
    "srv_luck_mult": "1", "srv_luck_until": "0",
    "srv_coins_mult": "1", "srv_coins_until": "0",
    "srv_gems_mult": "1", "srv_gems_until": "0",
    # Лимитированное Exclusive Egg (запускается из Админки)
    "lim_egg_active": "0",
    "lim_egg_name": "🩷 Cosmic Exclusive Egg",
    "lim_egg_price": "25000",
    "lim_egg_huge": "huge_pegasus",
    "lim_egg_until": "0",
    # Тиражный Ивент-Хуг (Limited Stock на сервер)
    "stock_huge_active": "0",
    "stock_huge_id": "huge_festive_cat",
    "stock_huge_total": "25",
    "stock_huge_left": "25",
    "stock_huge_chance": "0.15",
}


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self.settings: Dict[str, str] = dict(DEFAULT_SETTINGS)

    async def init(self) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("PRAGMA journal_mode=WAL")
            await conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT DEFAULT '',
                    full_name TEXT DEFAULT '',
                    coins INTEGER DEFAULT 1000,
                    diamonds INTEGER DEFAULT 50,
                    total_earned INTEGER DEFAULT 0,
                    current_biome TEXT DEFAULT 'town',
                    unlocked_biomes_json TEXT DEFAULT '["town"]',
                    dominus_gate INTEGER DEFAULT 0,
                    upgrades_json TEXT DEFAULT '{}',
                    auto_delete_json TEXT DEFAULT '[]',
                    magma_hp INTEGER DEFAULT 25000000,
                    afk_biome TEXT DEFAULT '',
                    afk_started_at INTEGER DEFAULT 0,
                    last_rank_claim INTEGER DEFAULT 0,
                    is_admin INTEGER DEFAULT 0,
                    is_banned INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS user_pets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    pet_id TEXT NOT NULL,
                    tier TEXT DEFAULT 'normal',
                    is_shiny INTEGER DEFAULT 0,
                    is_locked INTEGER DEFAULT 0,
                    equipped INTEGER DEFAULT 0,
                    serial_num INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_user_pets_uid ON user_pets(user_id);

                CREATE TABLE IF NOT EXISTS pet_collection (
                    user_id INTEGER NOT NULL,
                    entry_key TEXT NOT NULL,
                    PRIMARY KEY (user_id, entry_key)
                );

                CREATE TABLE IF NOT EXISTS pet_exists (
                    pet_key TEXT PRIMARY KEY,
                    total_count INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS user_boosts (
                    user_id INTEGER NOT NULL,
                    boost_key TEXT NOT NULL,
                    qty INTEGER DEFAULT 0,
                    active_until INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, boost_key)
                );

                CREATE TABLE IF NOT EXISTS promo_codes (
                    code TEXT PRIMARY KEY,
                    rew_kind TEXT NOT NULL,
                    rew_val INTEGER NOT NULL,
                    max_uses INTEGER DEFAULT 0,
                    used_count INTEGER DEFAULT 0,
                    active INTEGER DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS promo_uses (
                    code TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    PRIMARY KEY (code, user_id)
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            for k, v in DEFAULT_SETTINGS.items():
                await conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
            # Стартовый промокод для теста
            await conn.execute(
                "INSERT OR IGNORE INTO promo_codes (code, rew_kind, rew_val, max_uses, used_count, active) "
                "VALUES ('SPAWN2021', 'diamonds', 2500, 0, 0, 1)"
            )
            await conn.commit()
        await self.reload_settings()

    async def reload_settings(self) -> None:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute("SELECT key, value FROM settings")).fetchall()
        merged = dict(DEFAULT_SETTINGS)
        for k, v in rows:
            merged[str(k)] = str(v)
        self.settings = merged

    def cfg_str(self, key: str) -> str:
        return str(self.settings.get(key, DEFAULT_SETTINGS.get(key, "")))

    def cfg_int(self, key: str) -> int:
        try:
            return int(float(self.cfg_str(key) or 0))
        except ValueError:
            return 0

    def cfg_float(self, key: str) -> float:
        try:
            return float(self.cfg_str(key) or 0.0)
        except ValueError:
            return 0.0

    async def set_setting(self, key: str, value: Any) -> None:
        sval = str(value)
        self.settings[key] = sval
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, sval))
            await conn.commit()

    async def inc_setting(self, key: str, delta: int = 1) -> int:
        nxt = self.cfg_int(key) + int(delta)
        await self.set_setting(key, nxt)
        return nxt

    # -------------------- ПОЛЬЗОВАТЕЛИ --------------------

    async def ensure_user(self, uid: int, username: str = "", full_name: str = "") -> Tuple[Dict[str, Any], bool]:
        now = int(time.time())
        uname = (username or "").strip()
        fname = (full_name or "Player").strip()[:48]
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            row = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,))).fetchone()
            if row:
                if row["username"] != uname or row["full_name"] != fname:
                    await conn.execute("UPDATE users SET username = ?, full_name = ? WHERE user_id = ?", (uname, fname, uid))
                    await conn.commit()
                d = dict(row)
                d["username"] = uname
                d["full_name"] = fname
                return d, False

            is_adm = 1 if (config.OWNER_ID and uid == config.OWNER_ID) else 0
            await conn.execute(
                "INSERT INTO users (user_id, username, full_name, coins, diamonds, magma_hp, is_admin, created_at) "
                "VALUES (?, ?, ?, 1000, 50, ?, ?, ?)",
                (uid, uname, fname, config.MAGMA_CHEST_MAX_HP, is_adm, now),
            )
            # Стартовый питомец: Cat (надет сразу) + 1 стартовый буст Triple Coins
            await conn.execute(
                "INSERT INTO user_pets (user_id, pet_id, tier, is_shiny, is_locked, equipped, serial_num, created_at) "
                "VALUES (?, 'cat', 'normal', 0, 0, 1, 0, ?)",
                (uid, now),
            )
            await conn.execute("INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, 'cat:normal')", (uid,))
            await conn.execute(
                "INSERT OR IGNORE INTO user_boosts (user_id, boost_key, qty, active_until) VALUES (?, 'triple_coins', 1, 0)",
                (uid,),
            )
            await conn.commit()
            fresh = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,))).fetchone()
            return dict(fresh), True

    async def get_user(self, uid: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,))).fetchone()
            return dict(r) if r else None

    async def find_user(self, query: str) -> Optional[Dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return None
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            if q.isdigit():
                r = await (await conn.execute("SELECT * FROM users WHERE user_id = ?", (int(q),))).fetchone()
                return dict(r) if r else None
            clean = q.lstrip("@")
            r = await (await conn.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?) LIMIT 1", (clean,))).fetchone()
            if r:
                return dict(r)
            r = await (await conn.execute("SELECT * FROM users WHERE LOWER(full_name) LIKE LOWER(?) LIMIT 1", (f"%{clean}%",))).fetchone()
            return dict(r) if r else None

    async def update_user(self, uid: int, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(f"UPDATE users SET {cols} WHERE user_id = ?", [*fields.values(), uid])
            await conn.commit()

    async def add_currency(self, uid: int, coins: int = 0, diamonds: int = 0, earned: int = 0) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "UPDATE users SET coins = MAX(0, coins + ?), diamonds = MAX(0, diamonds + ?), total_earned = MAX(0, total_earned + ?) WHERE user_id = ?",
                (int(coins), int(diamonds), max(0, int(earned)), uid),
            )
            await conn.commit()

    async def is_admin(self, uid: int) -> bool:
        if config.OWNER_ID and uid == config.OWNER_ID:
            return True
        u = await self.get_user(uid)
        return bool(u and int(u.get("is_admin") or 0) == 1)

    # -------------------- ПИТОМЦЫ, EXIST-СЧЁТЧИК И КОЛЛЕКЦИЯ --------------------

    async def get_pets(self, uid: int, only_equipped: bool = False) -> List[Dict[str, Any]]:
        q = "SELECT * FROM user_pets WHERE user_id = ?"
        if only_equipped:
            q += " AND equipped = 1"
        q += " ORDER BY id DESC"
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute(q, (uid,))).fetchall()]

    async def get_pet(self, uid: int, inst_id: int) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            r = await (await conn.execute("SELECT * FROM user_pets WHERE id = ? AND user_id = ?", (inst_id, uid))).fetchone()
            return dict(r) if r else None

    async def add_pet(
        self,
        uid: int,
        pet_id: str,
        tier: str = "normal",
        is_shiny: int = 0,
        equipped: int = 0,
    ) -> Tuple[int, int]:
        """Добавляет питомца, обновляет Индекс и глобальный счётчик Exist (для Huge/Exclusive)."""
        meta = PETS.get(pet_id)
        if not meta:
            return 0, 0
        now = int(time.time())
        rar = meta["rar"]
        serial = 0
        async with aiosqlite.connect(self.path) as conn:
            if rar in ("huge", "exclusive"):
                ekey = f"{pet_id}:{tier}"
                await conn.execute(
                    "INSERT INTO pet_exists (pet_key, total_count) VALUES (?, 1) "
                    "ON CONFLICT(pet_key) DO UPDATE SET total_count = total_count + 1",
                    (ekey,),
                )
                r = await (await conn.execute("SELECT total_count FROM pet_exists WHERE pet_key = ?", (ekey,))).fetchone()
                serial = int(r[0]) if r else 1

            cur = await conn.execute(
                "INSERT INTO user_pets (user_id, pet_id, tier, is_shiny, is_locked, equipped, serial_num, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (uid, pet_id, tier, int(is_shiny), 1 if rar == "huge" else 0, int(equipped), serial, now),
            )
            iid = int(cur.lastrowid)
            await conn.execute(
                "INSERT OR IGNORE INTO pet_collection (user_id, entry_key) VALUES (?, ?)",
                (uid, f"{pet_id}:{tier}"),
            )
            await conn.commit()
            return iid, serial

    async def delete_pets(self, uid: int, inst_ids: List[int]) -> int:
        ids = [int(x) for x in inst_ids if int(x) > 0]
        if not ids:
            return 0
        ph = ",".join("?" for _ in ids)
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                f"DELETE FROM user_pets WHERE user_id = ? AND id IN ({ph}) AND is_locked = 0 AND equipped = 0",
                [uid, *ids],
            )
            await conn.commit()
            return int(cur.rowcount or 0)

    async def set_equipped_ids(self, uid: int, inst_ids: List[int]) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("UPDATE user_pets SET equipped = 0 WHERE user_id = ?", (uid,))
            if inst_ids:
                ph = ",".join("?" for _ in inst_ids)
                await conn.execute(f"UPDATE user_pets SET equipped = 1 WHERE user_id = ? AND id IN ({ph})", [uid, *inst_ids])
            await conn.commit()

    async def toggle_pet_lock(self, uid: int, inst_id: int) -> Tuple[bool, int]:
        async with aiosqlite.connect(self.path) as conn:
            r = await (await conn.execute("SELECT is_locked FROM user_pets WHERE id = ? AND user_id = ?", (inst_id, uid))).fetchone()
            if not r:
                return False, 0
            nxt = 0 if int(r[0] or 0) else 1
            await conn.execute("UPDATE user_pets SET is_locked = ? WHERE id = ? AND user_id = ?", (nxt, inst_id, uid))
            await conn.commit()
            return True, nxt

    async def get_collection_entries(self, uid: int) -> Set[str]:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute("SELECT entry_key FROM pet_collection WHERE user_id = ?", (uid,))).fetchall()
            return {str(r[0]) for r in rows}

    async def get_exist_count(self, pet_id: str, tier: str = "normal") -> int:
        async with aiosqlite.connect(self.path) as conn:
            r = await (await conn.execute("SELECT total_count FROM pet_exists WHERE pet_key = ?", (f"{pet_id}:{tier}",))).fetchone()
            return int(r[0]) if r else 0

    async def get_all_exists(self) -> Dict[str, int]:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute("SELECT pet_key, total_count FROM pet_exists")).fetchall()
            return {str(r[0]): int(r[1]) for r in rows}

    # -------------------- БУСТЫ --------------------

    async def get_boosts(self, uid: int) -> Dict[str, Dict[str, int]]:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute(
                "SELECT boost_key, qty, active_until FROM user_boosts WHERE user_id = ?", (uid,)
            )).fetchall()
        return {str(r[0]): {"qty": int(r[1] or 0), "active_until": int(r[2] or 0)} for r in rows}

    async def add_boost(self, uid: int, boost_key: str, delta: int = 1) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT INTO user_boosts (user_id, boost_key, qty, active_until) VALUES (?, ?, MAX(0, ?), 0) "
                "ON CONFLICT(user_id, boost_key) DO UPDATE SET qty = MAX(0, qty + ?)",
                (uid, boost_key, int(delta), int(delta)),
            )
            await conn.commit()

    async def activate_boost(self, uid: int, boost_key: str, dur_sec: int) -> Tuple[bool, str]:
        now = int(time.time())
        async with aiosqlite.connect(self.path) as conn:
            r = await (await conn.execute(
                "SELECT qty, active_until FROM user_boosts WHERE user_id = ? AND boost_key = ?", (uid, boost_key)
            )).fetchone()
            if not r or int(r[0] or 0) <= 0:
                return False, "У вас нет этого буста! Получите его в Rank Rewards или из сундуков."
            base = max(now, int(r[1] or 0))
            nxt_until = base + int(dur_sec)
            await conn.execute(
                "UPDATE user_boosts SET qty = qty - 1, active_until = ? WHERE user_id = ? AND boost_key = ?",
                (nxt_until, uid, boost_key),
            )
            await conn.commit()
            return True, f"✅ Буст активирован (+{dur_sec // 60} мин)!"

    # -------------------- ПРОМОКОДЫ, ТОПЫ И СТАТИСТИКА --------------------

    async def redeem_promo(self, uid: int, code: str) -> Tuple[bool, str]:
        clean = (code or "").strip().upper()
        if not clean:
            return False, "Введите промокод!"
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            p = await (await conn.execute("SELECT * FROM promo_codes WHERE UPPER(code) = ? AND active = 1", (clean,))).fetchone()
            if not p:
                return False, "Промокод не найден или отключён."
            if int(p["max_uses"] or 0) > 0 and int(p["used_count"] or 0) >= int(p["max_uses"]):
                return False, "Лимит активаций промокода исчерпан."
            used = await (await conn.execute("SELECT 1 FROM promo_uses WHERE code = ? AND user_id = ?", (p["code"], uid))).fetchone()
            if used:
                return False, "Вы уже активировали этот промокод!"

            kind, val = str(p["rew_kind"]), int(p["rew_val"])
            await conn.execute("INSERT INTO promo_uses (code, user_id) VALUES (?, ?)", (p["code"], uid))
            await conn.execute("UPDATE promo_codes SET used_count = used_count + 1 WHERE code = ?", (p["code"],))
            if kind == "coins":
                await conn.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (val, uid))
                lbl = f"+{val:,} 💰 Coins"
            else:
                await conn.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id = ?", (val, uid))
                lbl = f"+{val:,} 💎 Diamonds"
            await conn.commit()
            return True, f"🎟 Промокод {p['code']} активирован: {lbl}!"

    async def create_promo(self, code: str, kind: str, val: int, max_uses: int = 0) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT OR REPLACE INTO promo_codes (code, rew_kind, rew_val, max_uses, used_count, active) "
                "VALUES (?, ?, ?, ?, 0, 1)",
                (code.strip().upper(), kind, int(val), int(max_uses)),
            )
            await conn.commit()

    async def list_promos(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            return [dict(r) for r in await (await conn.execute("SELECT * FROM promo_codes ORDER BY code ASC")).fetchall()]

    async def get_top_users(self, mode: str = "earned", limit: int = 10) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as conn:
            conn.row_factory = aiosqlite.Row
            if mode == "huges":
                rows = await (await conn.execute(
                    """
                    SELECT u.user_id, u.full_name, u.username, COUNT(p.id) AS val
                    FROM users u
                    LEFT JOIN user_pets p ON u.user_id = p.user_id AND p.pet_id LIKE 'huge_%'
                    WHERE u.is_banned = 0
                    GROUP BY u.user_id
                    ORDER BY val DESC, u.total_earned DESC
                    LIMIT ?
                    """,
                    (limit,),
                )).fetchall()
                return [dict(r) for r in rows]
            if mode == "collection":
                rows = await (await conn.execute(
                    """
                    SELECT u.user_id, u.full_name, u.username, COUNT(c.entry_key) AS val
                    FROM users u
                    LEFT JOIN pet_collection c ON u.user_id = c.user_id
                    WHERE u.is_banned = 0
                    GROUP BY u.user_id
                    ORDER BY val DESC, u.total_earned DESC
                    LIMIT ?
                    """,
                    (limit,),
                )).fetchall()
                return [dict(r) for r in rows]
            col = "diamonds" if mode == "diamonds" else ("coins" if mode == "coins" else "total_earned")
            rows = await (await conn.execute(
                f"SELECT user_id, full_name, username, {col} AS val FROM users WHERE is_banned = 0 ORDER BY {col} DESC LIMIT ?",
                (limit,),
            )).fetchall()
            return [dict(r) for r in rows]

    async def get_all_active_uids(self) -> List[int]:
        async with aiosqlite.connect(self.path) as conn:
            rows = await (await conn.execute("SELECT user_id FROM users WHERE is_banned = 0")).fetchall()
            return [int(r[0]) for r in rows]

    async def get_global_stats(self) -> Dict[str, int]:
        async with aiosqlite.connect(self.path) as conn:
            u_cnt = (await (await conn.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
            p_cnt = (await (await conn.execute("SELECT COUNT(*) FROM user_pets")).fetchone())[0]
            h_cnt = (await (await conn.execute("SELECT COUNT(*) FROM user_pets WHERE pet_id LIKE 'huge_%'")).fetchone())[0]
        return {"users": int(u_cnt or 0), "pets": int(p_cnt or 0), "huges": int(h_cnt or 0)}


db = Database(config.DB_PATH)

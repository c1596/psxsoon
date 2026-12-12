"""Игровой движок PSX v1.0: сила петов (Best Friend), фарм, AFK, яйца, Golden/Fusing/Rainbow."""

from __future__ import annotations

import json
import random
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import config
from data_spawn import (
    BIOME_MAP,
    BIOME_ORDER,
    BOOSTS_META,
    COLLECTION_MILESTONES,
    EGG_MAP,
    MACHINE_ODDS,
    PETS,
    RARITIES,
    TIERS,
    UPGRADES_META,
    fmt_num,
    get_rank_for_score,
)
from database import db

# Активные игроки за последние 10 минут (RAM)
LAST_ACTIVE_TS: Dict[int, float] = {}


def touch_player(uid: int) -> None:
    LAST_ACTIVE_TS[int(uid)] = time.monotonic()


def get_playing_count() -> int:
    now = time.monotonic()
    stale = [u for u, ts in LAST_ACTIVE_TS.items() if (now - ts) > 600.0]
    for u in stale:
        LAST_ACTIVE_TS.pop(u, None)
    return len(LAST_ACTIVE_TS)


def parse_json_list(raw: Any) -> List[str]:
    try:
        arr = json.loads(raw or "[]") if isinstance(raw, str) else (raw or [])
        return [str(x) for x in arr] if isinstance(arr, list) else []
    except Exception:
        return []


def parse_json_dict(raw: Any) -> Dict[str, int]:
    try:
        d = json.loads(raw or "{}") if isinstance(raw, str) else (raw or {})
        return {str(k): int(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except Exception:
        return {}


def get_server_boosts() -> Dict[str, Any]:
    now = int(time.time())
    lu = db.cfg_int("srv_luck_until")
    cu = db.cfg_int("srv_coins_until")
    gu = db.cfg_int("srv_gems_until")
    return {
        "luck":  max(1.0, db.cfg_float("srv_luck_mult")) if lu > now else 1.0,
        "luck_left": max(0, lu - now),
        "coins": max(1.0, db.cfg_float("srv_coins_mult")) if cu > now else 1.0,
        "coins_left": max(0, cu - now),
        "gems":  max(1.0, db.cfg_float("srv_gems_mult")) if gu > now else 1.0,
        "gems_left": max(0, gu - now),
    }


def get_player_bonuses(u: Dict[str, Any], boosts_map: Dict[str, Dict[str, int]], col_cnt: int) -> Dict[str, Any]:
    now = int(time.time())
    up = parse_json_dict(u.get("upgrades_json"))
    srv = get_server_boosts()

    eq_slots = 4 + up.get("equip_slots", 0) + (1 if col_cnt >= 15 else 0)
    inv_cap = 50 + up.get("inv_space", 0) * 50 + (50 if col_cnt >= 35 else 0)
    dmg_mult = 1.0 + up.get("pet_dmg", 0) * 0.15
    luck_mult = (1.0 + up.get("egg_luck", 0) * 0.15) * (1.20 if col_cnt >= 60 else 1.0) * srv["luck"]
    gems_mult = (1.0 + up.get("more_gems", 0) * 0.20) * srv["gems"]
    coins_mult = 1.0 * srv["coins"]
    mh_lvl = up.get("multi_hatch", 0)
    max_hatch = 8 if mh_lvl >= 2 else (3 if mh_lvl >= 1 else 1)

    active_b: List[str] = []
    if boosts_map.get("triple_coins", {}).get("active_until", 0) > now:
        coins_mult *= 3.0
        active_b.append("💰x3")
    if boosts_map.get("triple_damage", {}).get("active_until", 0) > now:
        dmg_mult *= 3.0
        active_b.append("⚔️x3")
    if boosts_map.get("super_lucky", {}).get("active_until", 0) > now:
        luck_mult *= 2.0
        active_b.append("🍀x2")
    if boosts_map.get("ultra_lucky", {}).get("active_until", 0) > now:
        luck_mult *= 4.0
        active_b.append("🌟x4")

    return {
        "equip_slots": eq_slots,
        "inv_cap": inv_cap,
        "dmg_mult": dmg_mult,
        "luck_mult": luck_mult,
        "gems_mult": gems_mult,
        "coins_mult": coins_mult,
        "max_hatch": max_hatch,
        "active_boosts": active_b,
        "upgrades": up,
    }


def calc_best_regular_power(all_pets: List[Dict[str, Any]]) -> int:
    """Находит силу сильнейшего обычного (не Huge/Exclusive) питомца для пассивки Best Friend."""
    best = 10
    for p in all_pets:
        meta = PETS.get(p["pet_id"])
        if not meta or meta["rar"] in ("huge", "exclusive"):
            continue
        t_m = TIERS.get(p["tier"], TIERS["normal"])["mult"]
        sh_m = 1.5 if int(p.get("is_shiny") or 0) else 1.0
        pw = int(round(meta["power"] * t_m * sh_m))
        if pw > best:
            best = pw
    return best


def calc_pet_power(p: Dict[str, Any], best_reg_power: int) -> int:
    meta = PETS.get(p["pet_id"])
    if not meta:
        return 1
    t_m = TIERS.get(p["tier"], TIERS["normal"])["mult"]
    sh_m = 1.5 if int(p.get("is_shiny") or 0) else 1.0
    if meta["rar"] in ("huge", "exclusive"):
        bf = float(meta.get("bf_mult", 1.25))
        # У Golden/Rainbow Huge доп. бонус сверху
        tier_extra = 1.25 if p["tier"] == "rainbow" else (1.12 if p["tier"] == "golden" else 1.0)
        return max(100, int(round(best_reg_power * bf * tier_extra * (1.25 if sh_m > 1.0 else 1.0))))
    return max(1, int(round(meta["power"] * t_m * sh_m)))


def calc_team_power(all_pets: List[Dict[str, Any]], dmg_mult: float = 1.0) -> Tuple[int, int]:
    """Возвращает (сила_команды, сила_лучшего_обычного_пета)."""
    best_reg = calc_best_regular_power(all_pets)
    eq = [p for p in all_pets if int(p.get("equipped") or 0) == 1]
    raw = sum(calc_pet_power(p, best_reg) for p in eq)
    return max(1, int(round(raw * dmg_mult))), best_reg


def fmt_pet_name(p: Dict[str, Any]) -> str:
    meta = PETS.get(p["pet_id"], {"name": p["pet_id"], "ico": "🐾", "rar": "basic"})
    t_ico = TIERS.get(p["tier"], TIERS["normal"])["ico"]
    r_ico = RARITIES.get(meta["rar"], RARITIES["basic"])["ico"]
    sh = "✨" if int(p.get("is_shiny") or 0) else ""
    sn = f" #{int(p['serial_num']):04d}" if int(p.get("serial_num") or 0) > 0 else ""
    lck = "🔒" if int(p.get("is_locked") or 0) else ""
    return f"{r_ico}{t_ico}{meta['ico']} {meta['name']}{sh}{sn}{lck}"


async def equip_best_team(uid: int) -> Tuple[int, int]:
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    best_reg = calc_best_regular_power(all_pets)
    ranked = sorted(all_pets, key=lambda p: calc_pet_power(p, best_reg), reverse=True)
    chosen = [int(p["id"]) for p in ranked[: bon["equip_slots"]]]
    await db.set_equipped_ids(uid, chosen)
    tot_p = int(round(sum(calc_pet_power(p, best_reg) for p in ranked[: bon["equip_slots"]]) * bon["dmg_mult"]))
    return len(chosen), tot_p


# -------------------- ФАРМ ЦЕЛЕЙ, MAGMA CHEST И AFK --------------------

async def hit_biome_target(uid: int, biome_id: str, target_idx: int) -> Tuple[bool, str, Dict[str, Any]]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден.", {}
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    if biome_id not in unlocked or biome_id not in BIOME_MAP:
        return False, "Этот биом ещё закрыт!", {}

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    biome = BIOME_MAP[biome_id]
    targets = biome["targets"]
    if not (0 <= target_idx < len(targets)):
        return False, "Цель не найдена.", {}
    tgt = targets[target_idx]

    # Эффективность удара: если команда слабее цели, ломаем пропорционально; если сильнее — ваншот + бонус!
    ratio = min(1.0, team_pwr / max(1, tgt["hp"]))
    overkill = min(2.2, 1.0 + max(0.0, (team_pwr / max(1, tgt["hp"])) - 1.0) * 0.12)
    eff = max(0.25, ratio) * overkill

    coins_won = max(5, int(round(tgt["coins"] * eff * bon["coins_mult"] * random.uniform(0.92, 1.12))))
    gems_won = max(1, int(round(tgt["gems"] * eff * bon["gems_mult"] * random.uniform(0.88, 1.15))))
    await db.add_currency(uid, coins=coins_won, diamonds=gems_won, earned=coins_won)

    extra_notes: List[str] = []
    # Шанс дропа лутбокса с бустом на Сейфе (индекс 2)
    if target_idx == 2 and random.random() < 0.12:
        bkey = random.choice(list(BOOSTS_META.keys()))
        await db.add_boost(uid, bkey, 1)
        extra_notes.append(f"🎒 Лутбокс: +1 {BOOSTS_META[bkey]['ico']} {BOOSTS_META[bkey]['name']}!")

    # Постоянный Хуг из сейфов Mine: 💎 Huge Crystal Dog
    if biome_id == "mine" and target_idx == 2 and random.random() < (0.0005 * min(3.0, bon["luck_mult"])):
        _, sn = await db.add_pet(uid, "huge_crystal_dog", "normal", is_shiny=1 if random.random() < 0.05 else 0)
        extra_notes.append(f"👑💎 НЕВЕРОЯТНО! Из сейфа выпал HUGE CRYSTAL DOG #{sn:04d}!")

    return True, f"💥 {tgt['name']} сломан!", {
        "target": tgt["name"],
        "coins": coins_won,
        "gems": gems_won,
        "extra": extra_notes,
    }


async def hit_magma_chest(uid: int) -> Tuple[bool, str, Dict[str, Any]]:
    """Удар по Гигантскому Magma Chest в Volcano (с общим личным HP и жирным лутом за слом)."""
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден.", {}
    if "volcano" not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        return False, "Сначала откройте биом 🌋 Volcano (50M 💰)!", {}

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    cur_hp = max(1, int(u.get("magma_hp") or config.MAGMA_CHEST_MAX_HP))
    dmg = max(50_000, int(round(team_pwr * random.uniform(0.95, 1.15))))
    new_hp = max(0, cur_hp - dmg)

    coins_hit = max(1_000_000, int(round(12_000_000 * min(3.0, dmg / 3_000_000.0) * bon["coins_mult"])))
    gems_hit = max(2_500, int(round(6_500 * bon["gems_mult"])))
    extra: List[str] = []
    broken = False

    if new_hp <= 0:
        broken = True
        new_hp = config.MAGMA_CHEST_MAX_HP
        coins_hit += int(round(280_000_000 * bon["coins_mult"]))
        gems_hit += int(round(45_000 * bon["gems_mult"]))
        bkey = random.choice(list(BOOSTS_META.keys()))
        await db.add_boost(uid, bkey, 1)
        extra.append(f"🔥 MAGMA CHEST РАЗБИТ! +1 {BOOSTS_META[bkey]['ico']} {BOOSTS_META[bkey]['name']}!")
        if random.random() < (0.002 * min(3.0, bon["luck_mult"])):
            _, sn = await db.add_pet(uid, "huge_crystal_dog", "normal")
            extra.append(f"👑💎 ДЖЕКПОТ! Выпал HUGE CRYSTAL DOG #{sn:04d}!")

    await db.update_user(uid, magma_hp=new_hp)
    await db.add_currency(uid, coins=coins_hit, diamonds=gems_hit, earned=coins_hit)
    return True, ("🔥 Magma Chest разбит!" if broken else "🔥 Удар по Magma Chest!"), {
        "dmg": dmg,
        "hp_left": new_hp,
        "broken": broken,
        "coins": coins_hit,
        "gems": gems_hit,
        "extra": extra,
    }


async def claim_afk_farm(uid: int) -> Tuple[bool, str, Dict[str, Any]]:
    u = await db.get_user(uid)
    if not u or not u.get("afk_biome") or int(u.get("afk_started_at") or 0) <= 0:
        return False, "AFK-фарм не запущен.", {}
    now = int(time.time())
    elapsed = max(0, now - int(u["afk_started_at"]))
    if elapsed < 30:
        return False, f"⏳ Подождите хотя бы 30 сек (прошло {elapsed}с).", {}

    mins = min(float(config.AFK_MAX_MINUTES), elapsed / 60.0)
    b_id = str(u["afk_biome"])
    biome = BIOME_MAP.get(b_id, BIOME_MAP["town"])
    mid_tgt = biome["targets"][1]

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    team_pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    eff = max(0.35, min(1.8, team_pwr / max(1, mid_tgt["hp"])))
    ticks = mins * 3.5  # ~3.5 условных ящика в минуту
    coins = max(20, int(round(mid_tgt["coins"] * eff * ticks * bon["coins_mult"])))
    gems = max(5, int(round(mid_tgt["gems"] * eff * ticks * bon["gems_mult"])))

    await db.update_user(uid, afk_biome="", afk_started_at=0)
    await db.add_currency(uid, coins=coins, diamonds=gems, earned=coins)
    return True, f"⚡ AFK-фарм ({mins:.1f} мин) собран!", {"mins": mins, "biome": biome["name"], "coins": coins, "gems": gems}


# -------------------- ЯЙЦА (ОБЫЧНЫЕ, GOLDEN, DOMINUS, LIMITED EXCLUSIVE) --------------------

async def hatch_egg(uid: int, egg_id: str, golden: bool = False, qty: int = 1) -> Tuple[bool, str, Dict[str, Any]]:
    u = await db.get_user(uid)
    if not u:
        return False, "Игрок не найден.", {}

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)

    qty = max(1, min(bon["max_hatch"], int(qty)))
    if len(all_pets) >= bon["inv_cap"]:
        return False, f"🎒 Инвентарь полон ({len(all_pets)}/{bon['inv_cap']})! Удалите слабых петов или улучшите инвентарь.", {}

    # Особый случай: Лимитированное Exclusive Egg (за 💎 Diamonds)
    if egg_id == "limited_exclusive":
        now = int(time.time())
        if db.cfg_int("lim_egg_active") != 1 or db.cfg_int("lim_egg_until") <= now:
            return False, "⏳ Лимитированное Exclusive Egg сейчас закрыто!", {}
        unit_price = max(1, db.cfg_int("lim_egg_price"))
        tot_cost = unit_price * qty
        if int(u["diamonds"]) < tot_cost:
            return False, f"Недостаточно гемов! Нужно {fmt_num(tot_cost)} 💎.", {}
        await db.add_currency(uid, diamonds=-tot_cost)

        huge_id = db.cfg_str("lim_egg_huge")
        if huge_id not in PETS:
            huge_id = "huge_pegasus"
        pool = [
            ("ex_storm_cat",   "normal",  50.0),
            ("ex_nebula_dog",  "normal",  35.0),
            ("ex_galaxy_drag", "normal",  13.0),
            (huge_id,          "normal",   1.9),
            (huge_id,          "rainbow",  0.1),
        ]
        results: List[Dict[str, Any]] = []
        huge_hits: List[str] = []
        weights = [w for _, _, w in pool]
        for _ in range(qty):
            pid, tr, _ = random.choices(pool, weights=weights, k=1)[0]
            sh = 1 if random.random() < 0.04 else 0
            _, sn = await db.add_pet(uid, pid, tr, is_shiny=sh)
            results.append({"pet_id": pid, "tier": tr, "shiny": sh, "serial": sn, "deleted": False})
            if PETS[pid]["rar"] == "huge":
                huge_hits.append(f"{TIERS[tr]['ico']}👑 {PETS[pid]['name']} #{sn:04d}")
        return True, f"🩷 Открыто {db.cfg_str('lim_egg_name')} ×{qty}!", {"results": results, "huges": huge_hits, "deleted": 0}

    # Обычные / Golden / Dominus яйца (за 💰 Coins)
    egg = EGG_MAP.get(egg_id)
    if not egg:
        return False, "Яйцо не найдено.", {}
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    if egg["biome"] == "dominus":
        if int(u.get("dominus_gate") or 0) != 1:
            return False, "🔒 Сначала откройте 👑 Dominus Gate в Shop за 100 000 💎!", {}
    elif egg["biome"] not in unlocked:
        b_nm = BIOME_MAP.get(egg["biome"], {}).get("name", egg["biome"])
        return False, f"🔒 Сначала откройте биом {b_nm}!", {}

    unit_cost = egg["cost"] * (9 if golden else 1)
    tot_cost = unit_cost * qty
    if int(u["coins"]) < tot_cost:
        return False, f"Недостаточно монет! Нужно {fmt_num(tot_cost)} 💰 (у вас {fmt_num(u['coins'])} 💰).", {}

    await db.add_currency(uid, coins=-tot_cost)
    auto_del = set(parse_json_list(u.get("auto_delete_json")))
    tier = "golden" if golden else "normal"

    # Пересчёт весов с учётом удачи игрока и серверных бустов
    w_pool: List[Tuple[str, float]] = []
    for pid, base_w in egg["drops"]:
        rar = PETS[pid]["rar"]
        mult = bon["luck_mult"] if rar in ("epic", "legendary", "mythical", "huge") else 1.0
        w_pool.append((pid, base_w * mult))
    pids = [x[0] for x in w_pool]
    weights = [x[1] for x in w_pool]

    # Проверка активного тиражного Ивент-Хуга (Limited Stock)
    stock_on = db.cfg_int("stock_huge_active") == 1 and db.cfg_int("stock_huge_left") > 0
    stock_pid = db.cfg_str("stock_huge_id")
    stock_ch = db.cfg_float("stock_huge_chance")

    results = []
    huge_hits = []
    del_cnt = 0

    for _ in range(qty):
        picked_pid = random.choices(pids, weights=weights, k=1)[0]
        # Дополнительный ролл на тиражного Ивент-Хуга (если админ запустил!)
        if stock_on and stock_pid in PETS and db.cfg_int("stock_huge_left") > 0:
            if (random.random() * 100.0) < (stock_ch * min(3.0, bon["luck_mult"])):
                picked_pid = stock_pid
                await db.set_setting("stock_huge_left", max(0, db.cfg_int("stock_huge_left") - 1))

        rar = PETS[picked_pid]["rar"]
        sh = 1 if random.random() < 0.015 else 0
        should_del = (rar in auto_del) and (rar not in ("mythical", "exclusive", "huge")) and (sh == 0)

        if should_del:
            del_cnt += 1
            results.append({"pet_id": picked_pid, "tier": tier, "shiny": 0, "serial": 0, "deleted": True})
        else:
            _, sn = await db.add_pet(uid, picked_pid, tier, is_shiny=sh)
            results.append({"pet_id": picked_pid, "tier": tier, "shiny": sh, "serial": sn, "deleted": False})
            if rar == "huge":
                huge_hits.append(f"{TIERS[tier]['ico']}👑 {PETS[picked_pid]['name']} #{sn:04d}")

    return True, f"🥚 Открыто {egg['name']}{' (🌟 Golden)' if golden else ''} ×{qty}!", {
        "results": results,
        "huges": huge_hits,
        "deleted": del_cnt,
    }


# -------------------- 3 МАШИНЫ ЭВОЛЮЦИИ (GOLDEN / RAINBOW / FUSING) --------------------

async def run_tier_machine(uid: int, pet_id: str, from_tier: str, count: int) -> Tuple[bool, str]:
    """Golden Machine (normal -> golden) и Rainbow Machine (golden -> rainbow)."""
    count = max(1, min(6, int(count)))
    to_tier = "golden" if from_tier == "normal" else "rainbow"
    if to_tier == "rainbow":
        u = await db.get_user(uid)
        if "mine" not in set(parse_json_list((u or {}).get("unlocked_biomes_json"))):
            return False, "🔒 Rainbow Machine находится в ⛏ Mine (откройте биом Mine за 400K 💰)!"

    all_pets = await db.get_pets(uid)
    cands = [
        p for p in all_pets
        if p["pet_id"] == pet_id and p["tier"] == from_tier and int(p["is_locked"]) == 0 and int(p["equipped"]) == 0
    ]
    if len(cands) < count:
        return False, f"Недостаточно свободных копий (нужно {count}, доступно {len(cands)}; снятые с команды и без 🔒)."

    gem_cost = (100 if from_tier == "normal" else 400) * count
    u = await db.get_user(uid)
    if int(u["diamonds"]) < gem_cost:
        return False, f"Нужно {fmt_num(gem_cost)} 💎 Diamonds!"

    chosen_ids = [int(p["id"]) for p in cands[:count]]
    had_shiny = any(int(p["is_shiny"]) == 1 for p in cands[:count])
    await db.add_currency(uid, diamonds=-gem_cost)
    await db.delete_pets(uid, chosen_ids)

    chance = MACHINE_ODDS[count]
    meta = PETS[pet_id]
    if (random.random() * 100.0) < chance:
        sh = 1 if (had_shiny or random.random() < 0.02) else 0
        await db.add_pet(uid, pet_id, to_tier, is_shiny=sh)
        t_lbl = TIERS[to_tier]["ico"] + " " + TIERS[to_tier]["name"]
        return True, f"🎉 УСПЕХ ({chance}%)! Получен {t_lbl} {meta['ico']} {meta['name']}{' ✨' if sh else ''}!"
    return False, f"💨 Неудача ({chance}%) — {count} копий сгорели в машине. (Для 100% кладите 6 копий!)"


async def run_fusing_machine(uid: int, count: int = 3) -> Tuple[bool, str]:
    """Fusing Machine (Beach): сливает 3 / 6 / 12 свободных обычных петов в 1 более сильного."""
    u = await db.get_user(uid)
    if "beach" not in set(parse_json_list((u or {}).get("unlocked_biomes_json"))):
        return False, "🔒 Fusing Machine находится в 🏖 Beach (откройте биом Beach за 75K 💰)!"
    count = 12 if count >= 12 else (6 if count >= 6 else 3)
    gem_cost = 250 * count
    if int(u["diamonds"]) < gem_cost:
        return False, f"Нужно {fmt_num(gem_cost)} 💎 Diamonds!"

    all_pets = await db.get_pets(uid)
    pool = [
        p for p in all_pets
        if int(p["equipped"]) == 0 and int(p["is_locked"]) == 0 and PETS.get(p["pet_id"], {}).get("rar") not in ("huge", "exclusive")
    ]
    if len(pool) < count:
        return False, f"Нужно минимум {count} свободных петов (не в команде и без 🔒). У вас: {len(pool)}."

    best_reg = calc_best_regular_power(all_pets)
    # Берём `count` самых слабых свободных петов (утилизация хлама!)
    pool.sort(key=lambda p: calc_pet_power(p, best_reg))
    sacrificed = pool[:count]
    avg_p = sum(calc_pet_power(p, best_reg) for p in sacrificed) / count
    target_power = avg_p * (2.6 if count == 3 else (4.2 if count == 6 else 7.5))

    # Ищем ближайшего обычного/Golden пета из каталога Spawn World по целевой силе
    regular_catalog = [
        (pid, meta) for pid, meta in PETS.items()
        if meta["rar"] not in ("huge", "exclusive")
    ]
    res_tier = "golden" if (count >= 6 and random.random() < 0.45) else "normal"
    t_m = TIERS[res_tier]["mult"]
    best_pid = min(regular_catalog, key=lambda kv: abs((kv[1]["power"] * t_m) - target_power))[0]

    await db.add_currency(uid, diamonds=-gem_cost)
    await db.delete_pets(uid, [int(p["id"]) for p in sacrificed])
    await db.add_pet(uid, best_pid, res_tier, is_shiny=1 if random.random() < 0.02 else 0)
    m = PETS[best_pid]
    return True, f"🧬 Fusing ({count} петов) ➔ {TIERS[res_tier]['ico']}{m['ico']} {m['name']} (⚡ {fmt_num(m['power'] * t_m)})!"

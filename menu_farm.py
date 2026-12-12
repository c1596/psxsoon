"""Главное меню, Биомы Spawn World, Фарм, Magma Chest, AFK, Бусты, Ранги, Топы и Профиль."""

from __future__ import annotations

import random
import time
from typing import Any, Dict, List, Union

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup

import config
from data_spawn import (
    BIOME_MAP,
    BIOME_ORDER,
    BIOMES,
    BOOSTS_META,
    DOMINUS_GATE_COST_GEMS,
    RANKS,
    fmt_left,
    fmt_num,
    get_rank_for_score,
)
from database import db
from engine import (
    calc_team_power,
    claim_afk_farm,
    get_player_bonuses,
    get_server_boosts,
    hit_biome_target,
    hit_magma_chest,
    parse_json_list,
    touch_player,
)
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


class PromoFSM(StatesGroup):
    waiting_code = State()


def main_reply_kb(is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text="⛏ Фармить"), KeyboardButton(text="🥚 Яйца")],
        [KeyboardButton(text="🐾 Инвентарь"), KeyboardButton(text="🏭 Машины")],
        [KeyboardButton(text="🗺 Биомы"), KeyboardButton(text="🏆 Ранги и Топ")],
        [KeyboardButton(text="🧪 Бусты"), KeyboardButton(text="👤 Профиль")],
    ]
    if is_admin:
        rows.append([KeyboardButton(text="⚙️ Админка")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, input_field_placeholder="🐾 Pet Simulator X — Spawn World")


def _server_banner_block() -> List[Dict[str, Any]]:
    srv = get_server_boosts()
    tags: List[str] = []
    if srv["luck"] > 1.0:
        tags.append(f"🍀 Luck x{srv['luck']:g} ({fmt_left(srv['luck_left'])})")
    if srv["coins"] > 1.0:
        tags.append(f"💰 Coins x{srv['coins']:g} ({fmt_left(srv['coins_left'])})")
    if srv["gems"] > 1.0:
        tags.append(f"💎 Gems x{srv['gems']:g} ({fmt_left(srv['gems_left'])})")
    now = int(time.time())
    if db.cfg_int("lim_egg_active") == 1 and db.cfg_int("lim_egg_until") > now:
        tags.append(f"🩷 {db.cfg_str('lim_egg_name')} ({fmt_left(db.cfg_int('lim_egg_until') - now)})")
    if db.cfg_int("stock_huge_active") == 1 and db.cfg_int("stock_huge_left") > 0:
        tags.append(f"⏳ Тиражный Huge: {db.cfg_int('stock_huge_left')}/{db.cfg_int('stock_huge_total')}")
    if not tags:
        return []
    return [blk_paragraph(rt_bold("⚡ ИВЕНТ СЕРВЕРА: "), " • ".join(tags))]


# -------------------- /start --------------------

@router.message(CommandStart())
async def cmd_start(m: Message, state: FSMContext) -> None:
    await state.clear()
    uid = m.from_user.id
    touch_player(uid)
    u, is_new = await db.ensure_user(uid, m.from_user.username or "", m.from_user.full_name or "")
    await db.inc_setting("visits", 1)
    is_adm = await db.is_admin(uid)

    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])
    cur_b = BIOME_MAP.get(u["current_biome"], BIOME_MAP["town"])
    rk, _ = get_rank_for_score(int(u["total_earned"]))

    blocks = [
        *_server_banner_block(),
        blk_paragraph(rt_bold(f"🐾 Pet Simulator X ({config.BOT_VERSION}) — {config.WORLD_TITLE}")),
        blk_paragraph(
            "Добро пожаловать! Ломай монеты и сейфы, вылупляй яйца, открывай 9 биомов и охоться за редчайшими ",
            rt_bold("👑 Huge-питомцами"),
            "!" if not is_new else "!\n🎁 Тебе выданы стартовый 🐱 Cat, 1 000 💰, 50 💎 и 1 буст Triple Coins!",
        ),
        blk_table([
            [rt_bold("📍 Биом"), f"{cur_b['ico']} {cur_b['name']}"],
            [rt_bold("💰 Coins / 💎 Gems"), f"{fmt_num(u['coins'])} 💰  •  {fmt_num(u['diamonds'])} 💎"],
            [rt_bold("⚡ Сила команды"), f"{fmt_num(pwr)} ({sum(1 for p in all_pets if p['equipped'])}/{bon['equip_slots']})"],
            [rt_bold("🏆 Ранг"), f"{rk['ico']} {rk['name']}"],
        ]),
        blk_buttons([
            btn_cb("⛏ В бой / Фарм", "farm:home", style="success"),
            btn_cb("🥚 Магазин яиц", "eggs:tab:normal:0", style="primary"),
        ]),
        blk_buttons([
            btn_cb("🗺 Биомы (9)", "biomes:home"),
            btn_cb("🎁 Rank Rewards", "rank:home"),
        ]),
    ]
    await send_rich_screen(m, blocks, reply_kb=main_reply_kb(is_adm), force_new=True)


# -------------------- ⛏ ФАРМ ТЕКУЩЕГО БИОМА + MAGMA CHEST + AFK --------------------

async def render_farm_screen(
    target: Union[Message, CallbackQuery],
    uid: int,
    last_log: Optional[str] = None,
) -> None:
    u = await db.get_user(uid)
    b_id = u["current_biome"] if u["current_biome"] in BIOME_MAP else "town"
    biome = BIOME_MAP[b_id]
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])

    afk_on = bool(u.get("afk_biome") and int(u.get("afk_started_at") or 0) > 0)
    afk_sec = (int(time.time()) - int(u["afk_started_at"])) if afk_on else 0
    boosts_s = " ".join(bon["active_boosts"]) if bon["active_boosts"] else "нет"

    t_rows = [
        [rt_bold("📍 Локация"), f"{biome['ico']} {biome['name']}"],
        [rt_bold("💰 / 💎 Баланс"), f"{fmt_num(u['coins'])} 💰  •  {fmt_num(u['diamonds'])} 💎"],
        [rt_bold("⚡ Сила команды"), f"{fmt_num(pwr)} (бусты: {boosts_s})"],
    ]
    if b_id == "volcano":
        mhp = int(u.get("magma_hp") or config.MAGMA_CHEST_MAX_HP)
        pct = round((mhp / config.MAGMA_CHEST_MAX_HP) * 100, 1)
        t_rows.append([rt_bold("🔥 Magma Chest"), f"{fmt_num(mhp)} / {fmt_num(config.MAGMA_CHEST_MAX_HP)} ({pct}%)"])
    if afk_on:
        ab = BIOME_MAP.get(u["afk_biome"], biome)
        t_rows.append([rt_bold("⚡ AFK-фарм"), f"{ab['ico']} {ab['name']} ({fmt_left(min(afk_sec, config.AFK_MAX_MINUTES * 60))} / {config.AFK_MAX_MINUTES}м)"])

    blocks: List[Dict[str, Any]] = [
        *_server_banner_block(),
        blk_paragraph(rt_bold(f"⛏ ФАРМ — {biome['ico']} {biome['name']}")),
    ]
    if last_log:
        blocks.append(blk_paragraph(rt_italic(last_log)))
    blocks.append(blk_table(t_rows))

    # Таблица целей биома
    tgt_rows = [
        [rt_bold(t["name"]), f"❤️ {fmt_num(t['hp'])}", f"+{fmt_num(t['coins'])}💰 / +{fmt_num(t['gems'])}💎"]
        for t in biome["targets"]
    ]
    blocks.append(blk_table(tgt_rows, headers=["Цель", "HP", "Базовая награда"]))

    blocks.append(blk_buttons([
        btn_cb("🪙 Монеты", f"farm:hit:{b_id}:0", style="success"),
        btn_cb("📦 Ящик", f"farm:hit:{b_id}:1", style="primary"),
        btn_cb("🔐 Сейф", f"farm:hit:{b_id}:2", style="danger"),
    ]))
    if b_id == "volcano":
        blocks.append(blk_buttons([
            btn_cb("🔥 Ударить Magma Chest!", "farm:magma", style="danger"),
        ]))
    if afk_on:
        blocks.append(blk_buttons([
            btn_cb("🎁 Забрать AFK лут", "farm:afk_claim", style="success"),
            btn_cb("🗺 Сменить биом", "biomes:home"),
        ]))
    else:
        blocks.append(blk_buttons([
            btn_cb("⚡ Старт AFK (15м)", f"farm:afk_start:{b_id}", style="primary"),
            btn_cb("🗺 Сменить биом", "biomes:home"),
        ]))

    await send_rich_screen(target, blocks)


@router.message(F.text == "⛏ Фармить")
@router.message(Command("farm"))
async def msg_farm(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_farm_screen(m, m.from_user.id)


@router.callback_query(F.data == "farm:home")
async def cb_farm_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_farm_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("farm:hit:"))
async def cb_farm_hit(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, b_id, idx_s = cb.data.split(":")
    ok, msg, res = await hit_biome_target(cb.from_user.id, b_id, int(idx_s))
    if not ok:
        await cb.answer(msg, show_alert=True)
        return
    extra = (" • " + " ".join(res["extra"])) if res.get("extra") else ""
    log = f"{msg} +{fmt_num(res['coins'])} 💰, +{fmt_num(res['gems'])} 💎{extra}"
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(f"+{fmt_num(res['coins'])}💰 +{fmt_num(res['gems'])}💎", show_alert=bool(res.get("extra")))


@router.callback_query(F.data == "farm:magma")
async def cb_farm_magma(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg, res = await hit_magma_chest(cb.from_user.id)
    if not ok:
        await cb.answer(msg, show_alert=True)
        return
    extra = (" • " + " ".join(res["extra"])) if res.get("extra") else ""
    log = f"{msg} Урон: -{fmt_num(res['dmg'])} • +{fmt_num(res['coins'])} 💰, +{fmt_num(res['gems'])} 💎{extra}"
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(msg, show_alert=bool(res.get("broken")))


@router.callback_query(F.data.startswith("farm:afk_start:"))
async def cb_afk_start(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    b_id = cb.data.split(":")[2]
    await db.update_user(cb.from_user.id, afk_biome=b_id, afk_started_at=int(time.time()))
    await render_farm_screen(cb, cb.from_user.id, last_log="⚡ AFK-фарм запущен! Заходи через 1–15 минут за лутом.")
    await cb.answer("⚡ AFK-фарм запущен!")


@router.callback_query(F.data == "farm:afk_claim")
async def cb_afk_claim(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    ok, msg, res = await claim_afk_farm(cb.from_user.id)
    if not ok:
        await cb.answer(msg, show_alert=True)
        return
    log = f"{msg} +{fmt_num(res['coins'])} 💰, +{fmt_num(res['gems'])} 💎"
    await render_farm_screen(cb, cb.from_user.id, last_log=log)
    await cb.answer(log, show_alert=True)


# -------------------- 🗺 КАРТА БИОМОВ SPAWN WORLD + DOMINUS GATE --------------------

async def render_biomes_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    cur_b = str(u.get("current_biome") or "town")
    dom_on = int(u.get("dominus_gate") or 0) == 1

    t_rows: List[List[Any]] = []
    btn_rows: List[Dict[str, Any]] = []
    row_buf: List[Dict[str, Any]] = []

    for b in BIOMES:
        bid = b["id"]
        is_u = bid in unlocked
        is_cur = bid == cur_b
        st = "✅ Здесь" if is_cur else ("🟢 Открыт" if is_u else f"🔒 {fmt_num(b['cost'])}💰")
        t_rows.append([rt_bold(f"{b['ico']} {b['name']}"), st, b["facility"][:26]])

        lbl = f"{'✅ ' if is_cur else ''}{b['ico']} {b['name']}"
        if is_u:
            row_buf.append(btn_cb(lbl, f"biomes:go:{bid}", style="success" if is_cur else None))
        else:
            row_buf.append(btn_cb(f"🔓 {b['name']} ({fmt_num(b['cost'])})", f"biomes:buy:{bid}", style="primary"))
        if len(row_buf) == 3:
            btn_rows.append(blk_buttons(row_buf))
            row_buf = []
    if row_buf:
        btn_rows.append(blk_buttons(row_buf))

    t_rows.append([
        rt_bold("👑 Dominus Gate"),
        "✅ Открыты" if dom_on else f"🔒 {fmt_num(DOMINUS_GATE_COST_GEMS)}💎",
        "Секретный Dominus Egg (1B 💰)",
    ])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold("🗺 КАРТА SPAWN WORLD (9 БИОМОВ)")),
        blk_paragraph(f"Баланс: {fmt_num(u['coins'])} 💰  •  {fmt_num(u['diamonds'])} 💎"),
        blk_table(t_rows, headers=["Биом", "Статус", "Объект"]),
        *btn_rows,
    ]
    if not dom_on:
        blocks.append(blk_buttons([btn_cb(f"👑 Открыть Dominus Gate ({fmt_num(DOMINUS_GATE_COST_GEMS)}💎)", "biomes:dom", style="danger")]))
    blocks.append(blk_buttons([btn_cb("⛏ К фарму", "farm:home", style="success")]))
    await send_rich_screen(target, blocks)


@router.message(F.text == "🗺 Биомы")
@router.message(Command("biomes"))
async def msg_biomes(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_biomes_screen(m, m.from_user.id)


@router.callback_query(F.data == "biomes:home")
async def cb_biomes_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_biomes_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("biomes:go:"))
async def cb_biomes_go(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    bid = cb.data.split(":")[2]
    u = await db.get_user(cb.from_user.id)
    if bid not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        await cb.answer("Сначала купите этот биом!", show_alert=True)
        return
    await db.update_user(cb.from_user.id, current_biome=bid)
    await render_farm_screen(cb, cb.from_user.id, last_log=f"📍 Вы перешли в {BIOME_MAP[bid]['ico']} {BIOME_MAP[bid]['name']}!")
    await cb.answer(f"📍 {BIOME_MAP[bid]['name']}")


@router.callback_query(F.data.startswith("biomes:buy:"))
async def cb_biomes_buy(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    bid = cb.data.split(":")[2]
    b = BIOME_MAP.get(bid)
    if not b:
        return
    u = await db.get_user(cb.from_user.id)
    unlocked = parse_json_list(u.get("unlocked_biomes_json"))
    if bid in unlocked:
        await db.update_user(cb.from_user.id, current_biome=bid)
        await render_biomes_screen(cb, cb.from_user.id)
        await cb.answer("Уже открыт!")
        return
    idx = BIOME_ORDER.index(bid)
    if idx > 0 and BIOME_ORDER[idx - 1] not in unlocked:
        prev_b = BIOME_MAP[BIOME_ORDER[idx - 1]]
        await cb.answer(f"🔒 Сначала откройте {prev_b['ico']} {prev_b['name']}!", show_alert=True)
        return
    if int(u["coins"]) < b["cost"]:
        await cb.answer(f"Не хватает {fmt_num(b['cost'])} 💰!", show_alert=True)
        return
    unlocked.append(bid)
    import json
    await db.add_currency(cb.from_user.id, coins=-b["cost"])
    await db.update_user(cb.from_user.id, unlocked_biomes_json=json.dumps(unlocked), current_biome=bid)
    await cb.answer(f"🎉 Биом {b['ico']} {b['name']} открыт!", show_alert=True)
    await render_biomes_screen(cb, cb.from_user.id)


@router.callback_query(F.data == "biomes:dom")
async def cb_biomes_dom(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    u = await db.get_user(cb.from_user.id)
    if int(u.get("dominus_gate") or 0) == 1:
        await cb.answer("Dominus Gate уже открыты!")
        return
    if int(u["diamonds"]) < DOMINUS_GATE_COST_GEMS:
        await cb.answer(f"Нужно {fmt_num(DOMINUS_GATE_COST_GEMS)} 💎 Diamonds!", show_alert=True)
        return
    await db.add_currency(cb.from_user.id, diamonds=-DOMINUS_GATE_COST_GEMS)
    await db.update_user(cb.from_user.id, dominus_gate=1)
    await cb.answer("👑 Dominus Gate открыты! В магазине яиц доступен Dominus Egg (1B 💰)!", show_alert=True)
    await render_biomes_screen(cb, cb.from_user.id)


# -------------------- 🧪 БУСТЫ (BOOSTS) --------------------

async def render_boosts_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    bmap = await db.get_boosts(uid)
    now = int(time.time())
    t_rows = []
    b_btns: List[Dict[str, Any]] = []
    for bk, meta in BOOSTS_META.items():
        st = bmap.get(bk, {"qty": 0, "active_until": 0})
        left = max(0, st["active_until"] - now)
        status = f"🟢 {fmt_left(left)}" if left > 0 else "⚪️ выкл"
        t_rows.append([rt_bold(f"{meta['ico']} {meta['name']}"), f"{st['qty']} шт.", status])
        b_btns.append(btn_cb(f"{meta['ico']} {meta['name'].split()[0]} ({st['qty']})", f"boost:use:{bk}", style="success" if st["qty"] > 0 else None))

    blocks = [
        blk_paragraph(rt_bold("🧪 БУСТЫ ИГРОКА")),
        blk_paragraph("Бусты падают из 🔐 Сейфов, 🔥 Magma Chest и 🎁 Rank Rewards (время суммируется)."),
        blk_table(t_rows, headers=["Буст", "Запас", "Активен"]),
        blk_buttons(b_btns[:2]),
        blk_buttons(b_btns[2:]),
        blk_buttons([btn_cb("⛏ К фарму", "farm:home", style="primary"), btn_cb("🎁 Rank Rewards", "rank:home")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🧪 Бусты")
@router.message(Command("boosts"))
async def msg_boosts(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_boosts_screen(m, m.from_user.id)


@router.callback_query(F.data.startswith("boost:use:"))
async def cb_boost_use(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    bk = cb.data.split(":")[2]
    meta = BOOSTS_META.get(bk)
    if not meta:
        return
    ok, msg = await db.activate_boost(cb.from_user.id, bk, meta["dur_sec"])
    await cb.answer(msg, show_alert=not ok)
    await render_boosts_screen(cb, cb.from_user.id)


# -------------------- 🏆 РАНГИ (RANK REWARDS) И ЛИДЕРБОРДЫ --------------------

async def render_rank_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    earned = int(u.get("total_earned") or 0)
    cur_r, nxt_r = get_rank_for_score(earned)
    now = int(time.time())
    cd_left = max(0, (int(u.get("last_rank_claim") or 0) + config.RANK_REWARD_COOLDOWN_SEC) - now)

    info_rows = [
        [rt_bold("🏆 Текущий ранг"), f"{cur_r['ico']} {cur_r['name']}"],
        [rt_bold("💰 Заработано всего"), fmt_num(earned)],
        [rt_bold("🎯 След. ранг"), f"{nxt_r['ico']} {nxt_r['name']} ({fmt_num(nxt_r['need'])})" if nxt_r else "👑 MAX RANK!"],
        [rt_bold("🎁 Сундук ранга"), f"+{fmt_num(cur_r['coins'])}💰 • +{fmt_num(cur_r['gems'])}💎 • +{cur_r['boosts']} 🧪"],
        [rt_bold("⏳ Статус сундука"), "🟢 ГОТОВ К СБОРУ!" if cd_left <= 0 else f"⏳ {fmt_left(cd_left)}"],
    ]
    blocks = [
        blk_paragraph(rt_bold("🏆 РАНГИ И RANK REWARDS (раз в 6 часов)")),
        blk_table(info_rows),
        blk_buttons([
            btn_cb("🎁 Забрать Rank Reward" if cd_left <= 0 else f"⏳ Ждать {fmt_left(cd_left)}", "rank:claim", style="success" if cd_left <= 0 else None),
        ]),
        blk_buttons([
            btn_cb("🏆 Топ Богатства", "lb:earned", style="primary"),
            btn_cb("💎 Топ Гемов", "lb:diamonds"),
            btn_cb("👑 Топ Хугов", "lb:huges"),
        ]),
        blk_buttons([btn_cb("📖 Топ Коллекции", "lb:collection"), btn_cb("⛏ К фарму", "farm:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_leaderboard(target: Union[Message, CallbackQuery], mode: str = "earned") -> None:
    titles = {
        "earned": ("🏆 ТОП-10 ПО ЗАРАБОТКУ", "💰"),
        "diamonds": ("💎 ТОП-10 ПО ГЕМАМ", "💎"),
        "huges": ("👑 ТОП-10 ПО HUGE-ПЕТАМ", "👑"),
        "collection": ("📖 ТОП-10 ПО КОЛЛЕКЦИИ", "📖"),
    }
    title, unit = titles.get(mode, titles["earned"])
    rows_db = await db.get_top_users(mode, 10)
    meds = ["🥇", "🥈", "🥉"]
    t_rows = []
    for i, r in enumerate(rows_db, 1):
        m = meds[i - 1] if i <= 3 else f"#{i}"
        nm = str(r.get("full_name") or r["user_id"])[:18]
        t_rows.append([rt_bold(m), nm, (f"{fmt_num(r['val'])} {unit}", "right")])
    if not t_rows:
        t_rows.append(["—", "Пока пусто", "0"])

    blocks = [
        blk_paragraph(rt_bold(title)),
        blk_table(t_rows, headers=["#", "Игрок", "Результат"]),
        blk_buttons([
            btn_cb("💰 Богатство", "lb:earned", style="primary" if mode == "earned" else None),
            btn_cb("💎 Гемы", "lb:diamonds", style="primary" if mode == "diamonds" else None),
            btn_cb("👑 Хуги", "lb:huges", style="primary" if mode == "huges" else None),
        ]),
        blk_buttons([btn_cb("📖 Коллекция", "lb:collection", style="primary" if mode == "collection" else None), btn_cb("🏆 К рангам", "rank:home")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🏆 Ранги и Топ")
@router.message(Command("ranks", "top"))
async def msg_ranks(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_rank_screen(m, m.from_user.id)


@router.callback_query(F.data == "rank:home")
async def cb_rank_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_rank_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "rank:claim")
async def cb_rank_claim(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    u = await db.get_user(uid)
    now = int(time.time())
    cd_left = (int(u.get("last_rank_claim") or 0) + config.RANK_REWARD_COOLDOWN_SEC) - now
    if cd_left > 0:
        await cb.answer(f"⏳ Сундук ранга будет готов через {fmt_left(cd_left)}!", show_alert=True)
        return
    cur_r, _ = get_rank_for_score(int(u.get("total_earned") or 0))
    await db.update_user(uid, last_rank_claim=now)
    await db.add_currency(uid, coins=cur_r["coins"], diamonds=cur_r["gems"], earned=cur_r["coins"])
    got_b: List[str] = []
    for _ in range(cur_r["boosts"]):
        bk = random.choice(list(BOOSTS_META.keys()))
        await db.add_boost(uid, bk, 1)
        got_b.append(BOOSTS_META[bk]["ico"])
    await cb.answer(
        f"🎁 Rank Reward ({cur_r['name']}): +{fmt_num(cur_r['coins'])}💰, +{fmt_num(cur_r['gems'])}💎, бусты {' '.join(got_b)}!",
        show_alert=True,
    )
    await render_rank_screen(cb, uid)


@router.callback_query(F.data.startswith("lb:"))
async def cb_lb(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_leaderboard(cb, cb.data.split(":")[1])
    await cb.answer()


# -------------------- 👤 ПРОФИЛЬ И ПРОМОКОДЫ --------------------

async def render_profile_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    pwr, _ = calc_team_power(all_pets, bon["dmg_mult"])
    huges = sum(1 for p in all_pets if p["pet_id"].startswith("huge_"))
    rk, _ = get_rank_for_score(int(u["total_earned"]))
    unlocked = parse_json_list(u.get("unlocked_biomes_json"))

    blocks = [
        blk_paragraph(rt_bold(f"👤 ПРОФИЛЬ — {u['full_name']}")),
        blk_table([
            [rt_bold("🏆 Ранг"), f"{rk['ico']} {rk['name']}"],
            [rt_bold("💰 Coins"), fmt_num(u["coins"])],
            [rt_bold("💎 Diamonds"), fmt_num(u["diamonds"])],
            [rt_bold("⚡ Сила команды"), f"{fmt_num(pwr)} ({sum(1 for p in all_pets if p['equipped'])}/{bon['equip_slots']})"],
            [rt_bold("🐾 Питомцы / 👑 Huge"), f"{len(all_pets)}/{bon['inv_cap']}  •  👑 {huges} Huge"],
            [rt_bold("🗺 Биомы / 📖 Индекс"), f"{len(unlocked)}/9  •  {col_cnt} открыто"],
        ]),
        blk_buttons([
            btn_cb("🎟 Ввести промокод", "promo:ask", style="primary"),
            btn_cb("📖 Pet Collection", "idx:0"),
        ]),
        blk_buttons([
            btn_cb("🎁 Rank Rewards", "rank:home", style="success"),
            btn_cb("🧪 Бусты", "boost:open"),
        ]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "👤 Профиль")
@router.message(Command("profile"))
async def msg_profile(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_profile_screen(m, m.from_user.id)


@router.callback_query(F.data == "boost:open")
async def cb_boost_open(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_boosts_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "promo:ask")
async def cb_promo_ask(cb: CallbackQuery, state: FSMContext) -> None:
    touch_player(cb.from_user.id)
    await state.set_state(PromoFSM.waiting_code)
    await cb.message.answer("🎟 Введите промокод (например, <code>SPAWN2021</code>):", parse_mode="HTML")
    await cb.answer()


@router.message(Command("promo"))
async def cmd_promo(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await state.set_state(PromoFSM.waiting_code)
        await m.answer("🎟 Введите промокод (например, <code>SPAWN2021</code>):", parse_mode="HTML")
        return
    _, msg = await db.redeem_promo(m.from_user.id, parts[1])
    await m.answer(msg)


@router.message(PromoFSM.waiting_code)
async def fsm_promo_code(m: Message, state: FSMContext) -> None:
    await state.clear()
    _, msg = await db.redeem_promo(m.from_user.id, m.text or "")
    await m.answer(msg)

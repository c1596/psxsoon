"""4 каноничные машины Spawn World: Golden (Shop), Upgrades (Forest), Fusing (Beach), Rainbow (Mine)."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any, Dict, List, Union

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_spawn import MACHINE_ODDS, PETS, UPGRADES_META, fmt_num
from database import db
from engine import parse_json_dict, parse_json_list, run_fusing_machine, run_tier_machine, touch_player
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


async def render_machines_hub(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    blocks = [
        blk_paragraph(rt_bold("🏭 МАШИНЫ SPAWN WORLD")),
        blk_paragraph(f"Баланс: {fmt_num(u['diamonds'])} 💎 Diamonds"),
        blk_table([
            [rt_bold("🌟 Golden Machine"), "Shop", "✅ Доступна (x3 силы)"],
            [rt_bold("⬆️ Upgrades"), "🌲 Forest", "✅ Доступна" if "forest" in unlocked else "🔒 Откройте Forest"],
            [rt_bold("🧬 Fusing Machine"), "🏖 Beach", "✅ Доступна" if "beach" in unlocked else "🔒 Откройте Beach"],
            [rt_bold("🌈 Rainbow Machine"), "⛏ Mine", "✅ Доступна (x7 силы)" if "mine" in unlocked else "🔒 Откройте Mine"],
        ], headers=["Машина", "Локация", "Статус"]),
        blk_buttons([
            btn_cb("🌟 Golden", "mch:tier:normal", style="primary"),
            btn_cb("⬆️ Upgrades", "mch:upg", style="success"),
        ]),
        blk_buttons([
            btn_cb("🧬 Fusing", "mch:fuse"),
            btn_cb("🌈 Rainbow", "mch:tier:golden", style="danger"),
        ]),
    ]
    await send_rich_screen(target, blocks)


async def render_tier_machine_picker(target: Union[Message, CallbackQuery], uid: int, from_tier: str) -> None:
    all_pets = await db.get_pets(uid)
    free = [
        p for p in all_pets
        if p["tier"] == from_tier and int(p["equipped"]) == 0 and int(p["is_locked"]) == 0
    ]
    cnt_map = Counter(p["pet_id"] for p in free)
    title = "🌟 GOLDEN MACHINE (Shop)" if from_tier == "normal" else "🌈 RAINBOW MACHINE (Mine)"
    desc = "Отдайте 1–6 одинаковых обычных петов (13%..100%) ➔ 🌟 Golden (x3)!" if from_tier == "normal" else "Отдайте 1–6 одинаковых Golden петов (13%..100%) ➔ 🌈 Rainbow (x7)!"

    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for pid, cnt in cnt_map.most_common(9):
        m = PETS.get(pid)
        if not m:
            continue
        best_n = min(6, cnt)
        t_rows.append([rt_bold(f"{m['ico']} {m['name']}"), f"{cnt} шт.", f"до {MACHINE_ODDS[best_n]}%"])
        buf.append(btn_cb(f"{m['ico']} {m['name'][:11]} ({cnt})", f"mch:pick:{from_tier}:{pid}", style="success" if cnt >= 6 else "primary"))
        if len(buf) == 3:
            btn_rows.append(blk_buttons(buf))
            buf = []
    if buf:
        btn_rows.append(blk_buttons(buf))
    if not t_rows:
        t_rows.append(["Нет свободных петов", "0", "Снимите с команды / 🔒"])

    blocks = [
        blk_paragraph(rt_bold(title)),
        blk_paragraph(rt_italic(desc)),
        blk_table(t_rows, headers=["Питомец", "Свободно", "Макс. шанс"]),
        *btn_rows,
        blk_buttons([btn_cb("🔙 К машинам", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_tier_machine_confirm(target: Union[Message, CallbackQuery], uid: int, from_tier: str, pet_id: str) -> None:
    all_pets = await db.get_pets(uid)
    cnt = sum(
        1 for p in all_pets
        if p["pet_id"] == pet_id and p["tier"] == from_tier and int(p["equipped"]) == 0 and int(p["is_locked"]) == 0
    )
    m = PETS.get(pet_id)
    if not m or cnt <= 0:
        await render_tier_machine_picker(target, uid, from_tier)
        return
    gem_per = 100 if from_tier == "normal" else 400
    t_rows = [
        [f"{n} копий", f"{MACHINE_ODDS[n]}%", f"{fmt_num(gem_per * n)} 💎"]
        for n in range(1, min(6, cnt) + 1)
    ]
    btns = [
        btn_cb(f"{n} шт ({MACHINE_ODDS[n]}%)", f"mch:run:{from_tier}:{pet_id}:{n}", style="success" if n == 6 else "primary")
        for n in range(1, min(6, cnt) + 1)
    ]
    blocks = [
        blk_paragraph(rt_bold(f"{'🌟 Golden' if from_tier == 'normal' else '🌈 Rainbow'} — {m['ico']} {m['name']} (в наличии: {cnt})")),
        blk_table(t_rows, headers=["Кол-во", "Шанс", "Цена"]),
        blk_buttons(btns[:3]),
    ]
    if len(btns) > 3:
        blocks.append(blk_buttons(btns[3:]))
    blocks.append(blk_buttons([btn_cb("🔙 Назад", f"mch:tier:{from_tier}")]))
    await send_rich_screen(target, blocks)


async def render_fusing_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    all_pets = await db.get_pets(uid)
    free_cnt = sum(
        1 for p in all_pets
        if int(p["equipped"]) == 0 and int(p["is_locked"]) == 0 and PETS.get(p["pet_id"], {}).get("rar") not in ("huge", "exclusive")
    )
    blocks = [
        blk_paragraph(rt_bold("🧬 FUSING MACHINE (🏖 Beach)")),
        blk_paragraph(f"Сливает самых слабых свободных петов (в наличии: {free_cnt} шт.) в 1 более сильного!"),
        blk_table([
            [rt_bold("3 пета"), "Сила ~x2.6", "750 💎"],
            [rt_bold("6 петов"), "Сила ~x4.2 (шанс 🌟 Golden!)", "1 500 💎"],
            [rt_bold("12 петов"), "Сила ~x7.5 (шанс 🌟 Golden!)", "3 000 💎"],
        ], headers=["Слияние", "Результат", "Цена"]),
        blk_buttons([
            btn_cb("🧬 Слить 3", "mch:fgo:3", style="primary"),
            btn_cb("🧬 Слить 6", "mch:fgo:6", style="success"),
            btn_cb("🧬 Слить 12", "mch:fgo:12", style="danger"),
        ]),
        blk_buttons([btn_cb("🔙 К машинам", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_upgrades_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    if "forest" not in set(parse_json_list(u.get("unlocked_biomes_json"))):
        blocks = [
            blk_paragraph(rt_bold("⬆️ UPGRADES (🌲 Forest)")),
            blk_paragraph("🔒 Сначала откройте биом 🌲 Forest за 10 000 💰!"),
            blk_buttons([btn_cb("🗺 Открыть Forest", "biomes:home", style="primary"), btn_cb("🔙 К машинам", "mch:home")]),
        ]
        await send_rich_screen(target, blocks)
        return

    up = parse_json_dict(u.get("upgrades_json"))
    t_rows = []
    btn_rows: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    for k, meta in UPGRADES_META.items():
        lv = up.get(k, 0)
        mx = meta["max"]
        if lv >= mx:
            cost_s = "✅ MAX"
        else:
            c = meta["costs"][lv]
            cost_s = f"{fmt_num(c)} 💎"
            buf.append(btn_cb(f"{meta['name'].split()[0]} L.{lv + 1} ({fmt_num(c)}💎)", f"mch:ubuy:{k}", style="success" if int(u["diamonds"]) >= c else None))
            if len(buf) == 2:
                btn_rows.append(blk_buttons(buf))
                buf = []
        t_rows.append([rt_bold(meta["name"]), f"{lv}/{mx}", cost_s])
    if buf:
        btn_rows.append(blk_buttons(buf))

    blocks = [
        blk_paragraph(rt_bold(f"⬆️ UPGRADES (🌲 Forest) — {fmt_num(u['diamonds'])} 💎")),
        blk_table(t_rows, headers=["Улучшение", "Ур.", "Цена"]),
        *btn_rows,
        blk_buttons([btn_cb("🔙 К машинам", "mch:home")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🏭 Машины")
@router.message(Command("machines"))
async def msg_machines(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_machines_hub(m, m.from_user.id)


@router.callback_query(F.data == "mch:home")
async def cb_mch_home(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_machines_hub(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:tier:"))
async def cb_mch_tier(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_tier_machine_picker(cb, cb.from_user.id, cb.data.split(":")[2])
    await cb.answer()


@router.callback_query(F.data.startswith("mch:pick:"))
async def cb_mch_pick(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, ft, pid = cb.data.split(":")
    await render_tier_machine_confirm(cb, cb.from_user.id, ft, pid)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:run:"))
async def cb_mch_run(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, ft, pid, n_s = cb.data.split(":")
    _, msg = await run_tier_machine(cb.from_user.id, pid, ft, int(n_s))
    await cb.answer(msg, show_alert=True)
    await render_tier_machine_picker(cb, cb.from_user.id, ft)


@router.callback_query(F.data == "mch:fuse")
async def cb_mch_fuse(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_fusing_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:fgo:"))
async def cb_mch_fgo(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, msg = await run_fusing_machine(cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer(msg, show_alert=True)
    await render_fusing_screen(cb, cb.from_user.id)


@router.callback_query(F.data == "mch:upg")
async def cb_mch_upg(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_upgrades_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("mch:ubuy:"))
async def cb_mch_ubuy(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    k = cb.data.split(":")[2]
    meta = UPGRADES_META.get(k)
    if not meta:
        return
    u = await db.get_user(cb.from_user.id)
    up = parse_json_dict(u.get("upgrades_json"))
    lv = up.get(k, 0)
    if lv >= meta["max"]:
        await cb.answer("Уже MAX!")
        return
    cost = meta["costs"][lv]
    if int(u["diamonds"]) < cost:
        await cb.answer(f"Нужно {fmt_num(cost)} 💎!", show_alert=True)
        return
    up[k] = lv + 1
    await db.add_currency(cb.from_user.id, diamonds=-cost)
    await db.update_user(cb.from_user.id, upgrades_json=json.dumps(up))
    await cb.answer(f"✅ {meta['name']} ➔ Уровень {lv + 1}!", show_alert=True)
    await render_upgrades_screen(cb, cb.from_user.id)

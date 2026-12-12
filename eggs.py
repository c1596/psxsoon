"""Магазин яиц (Обычные, 🌟 Golden, 👑 Dominus, 🩷 Limited Exclusive) и Auto-Delete."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Union

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_spawn import BIOME_MAP, EGG_MAP, EGGS, PETS, RARITIES, TIERS, fmt_left, fmt_num
from database import db
from engine import get_player_bonuses, hatch_egg, parse_json_list, touch_player
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


async def render_eggs_list(target: Union[Message, CallbackQuery], uid: int, tab: str = "normal", page: int = 0) -> None:
    u = await db.get_user(uid)
    unlocked = set(parse_json_list(u.get("unlocked_biomes_json")))
    dom_on = int(u.get("dominus_gate") or 0) == 1
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    now = int(time.time())
    lim_on = db.cfg_int("lim_egg_active") == 1 and db.cfg_int("lim_egg_until") > now

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🥚 EGG SHOP — {'🌟 GOLDEN (×9)' if tab == 'golden' else '🩷 LIMITED' if tab == 'limited' else 'Обычные яйца'}")),
        blk_paragraph(f"💰 {fmt_num(u['coins'])}  •  💎 {fmt_num(u['diamonds'])}  •  🍀 Удача: x{bon['luck_mult']:.2f}  •  Макс. за раз: x{bon['max_hatch']}"),
        blk_buttons([
            btn_cb("🥚 Обычные", "eggs:tab:normal:0", style="primary" if tab == "normal" else None),
            btn_cb("🌟 Golden", "eggs:tab:golden:0", style="primary" if tab == "golden" else None),
            btn_cb(f"🩷 Limited{' 🟢' if lim_on else ''}", "eggs:tab:limited:0", style="danger" if tab == "limited" else None),
        ]),
    ]

    if tab == "limited":
        if not lim_on:
            blocks.append(blk_paragraph(rt_italic("⏳ Лимитированное Exclusive Egg сейчас закрыто. Следи за анонсами ивентов!")))
        else:
            ename = db.cfg_str("lim_egg_name")
            price = db.cfg_int("lim_egg_price")
            huge_id = db.cfg_str("lim_egg_huge")
            h_meta = PETS.get(huge_id, PETS["huge_pegasus"])
            ex_n = await db.get_exist_count(huge_id, "normal")
            ex_rb = await db.get_exist_count(huge_id, "rainbow")
            left = db.cfg_int("lim_egg_until") - now
            blocks.append(blk_table([
                [rt_bold("🩷 Яйцо"), f"{ename} (⏳ {fmt_left(left)})"],
                [rt_bold("💎 Цена"), f"{fmt_num(price)} 💎 Diamonds"],
                [rt_bold("👑 Главный Huge"), f"{h_meta['ico']} {h_meta['name']} (1.9% | Exist: {ex_n})"],
                [rt_bold("🌈 Rainbow Huge"), f"🌈{h_meta['ico']} {h_meta['name']} (0.1% | Exist: {ex_rb})"],
                [rt_bold("🩷 Exclusive"), "Storm Cat (50%) • Nebula Dog (35%) • Galaxy Dominus (13%)"],
            ]))
            h_btns = [btn_cb(f"🩷 Открыть x1 ({fmt_num(price)}💎)", "eggs:hatch:limited_exclusive:0:1", style="danger")]
            if bon["max_hatch"] >= 3:
                h_btns.append(btn_cb("x3", "eggs:hatch:limited_exclusive:0:3", style="primary"))
            if bon["max_hatch"] >= 8:
                h_btns.append(btn_cb("x8", "eggs:hatch:limited_exclusive:0:8", style="success"))
            blocks.append(blk_buttons(h_btns))
    else:
        is_gold = tab == "golden"
        per = 6
        tp = max(1, (len(EGGS) + per - 1) // per)
        page = max(0, min(page, tp - 1))
        chunk = EGGS[page * per : (page + 1) * per]

        t_rows = []
        btn_buf: List[Dict[str, Any]] = []
        btn_rows: List[Dict[str, Any]] = []
        for e in chunk:
            ok_b = dom_on if e["biome"] == "dominus" else (e["biome"] in unlocked)
            cost = e["cost"] * (9 if is_gold else 1)
            b_lbl = "👑 Gate" if e["biome"] == "dominus" else BIOME_MAP[e["biome"]]["name"]
            t_rows.append([
                rt_bold(f"{'🌟' if is_gold else ''}{e['ico']} {e['name']}"),
                f"{fmt_num(cost)} 💰",
                "✅" if ok_b else f"🔒 {b_lbl}",
            ])
            btn_buf.append(btn_cb(
                f"{e['ico']} {e['name'].replace(' Egg', '')}",
                f"eggs:v:{e['id']}:{'1' if is_gold else '0'}:{page}",
                style="success" if ok_b else None,
            ))
            if len(btn_buf) == 3:
                btn_rows.append(blk_buttons(btn_buf))
                btn_buf = []
        if btn_buf:
            btn_rows.append(blk_buttons(btn_buf))

        blocks.append(blk_table(t_rows, headers=["Яйцо", "Цена", "Доступ"]))
        blocks.extend(btn_rows)
        nav: List[Dict[str, Any]] = []
        if page > 0:
            nav.append(btn_cb("⬅️ Назад", f"eggs:tab:{tab}:{page - 1}"))
        nav.append(btn_cb(f"Стр. {page + 1}/{tp}", "noop"))
        if page < tp - 1:
            nav.append(btn_cb("Вперёд ➡️", f"eggs:tab:{tab}:{page + 1}"))
        blocks.append(blk_buttons(nav))

    auto_del = parse_json_list(u.get("auto_delete_json"))
    blocks.append(blk_buttons([
        btn_cb(f"🗑 Auto-Delete ({len(auto_del)})", "eggs:autodel"),
        btn_cb("⛏ К фарму", "farm:home"),
    ]))
    await send_rich_screen(target, blocks)


async def render_egg_detail(
    target: Union[Message, CallbackQuery],
    uid: int,
    egg_id: str,
    golden: bool,
    back_page: int = 0,
    hatch_summary: Optional[Dict[str, Any]] = None,
) -> None:
    egg = EGG_MAP.get(egg_id)
    if not egg:
        await render_eggs_list(target, uid, "normal", 0)
        return
    u = await db.get_user(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    cost = egg["cost"] * (9 if golden else 1)

    t_rows = []
    for pid, ch in egg["drops"]:
        m = PETS[pid]
        r_ico = RARITIES[m["rar"]]["ico"]
        pw_s = "Best Friend" if m["rar"] == "huge" else fmt_num(m["power"] * (3 if golden else 1))
        t_rows.append([rt_bold(f"{r_ico}{m['ico']} {m['name']}"), f"⚡ {pw_s}", (f"{ch:g}%", "right")])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"{'🌟 GOLDEN ' if golden else ''}{egg['ico']} {egg['name']} — {fmt_num(cost)} 💰")),
        blk_paragraph(f"Ваш баланс: {fmt_num(u['coins'])} 💰  •  🍀 Удача: x{bon['luck_mult']:.2f}"),
        blk_table(t_rows, headers=["Питомец", "Сила", "Шанс"]),
    ]

    if hatch_summary:
        res = hatch_summary["results"]
        counts: Dict[str, int] = {}
        for item in res:
            m = PETS[item["pet_id"]]
            lbl = f"{RARITIES[m['rar']]['ico']}{TIERS[item['tier']]['ico']}{m['ico']} {m['name']}{' ✨' if item['shiny'] else ''}{' (🗑)' if item['deleted'] else ''}"
            counts[lbl] = counts.get(lbl, 0) + 1
        out_txt = ", ".join(f"{k} ×{v}" for k, v in counts.items())
        blocks.append(blk_paragraph(rt_bold("🎉 Выпало: "), out_txt))
        if hatch_summary.get("huges"):
            blocks.append(blk_paragraph(rt_bold("🚨👑 HUGE DROP: "), ", ".join(hatch_summary["huges"])))

    g_flag = "1" if golden else "0"
    h_btns = [btn_cb(f"🥚 x1 ({fmt_num(cost)})", f"eggs:hatch:{egg_id}:{g_flag}:1:{back_page}", style="success")]
    if bon["max_hatch"] >= 3:
        h_btns.append(btn_cb(f"x3 ({fmt_num(cost * 3)})", f"eggs:hatch:{egg_id}:{g_flag}:3:{back_page}", style="primary"))
    if bon["max_hatch"] >= 8:
        h_btns.append(btn_cb(f"x8 ({fmt_num(cost * 8)})", f"eggs:hatch:{egg_id}:{g_flag}:8:{back_page}", style="danger"))
    blocks.append(blk_buttons(h_btns))
    blocks.append(blk_buttons([
        btn_cb("🔙 К списку яиц", f"eggs:tab:{'golden' if golden else 'normal'}:{back_page}"),
        btn_cb("🐾 Инвентарь", "inv:p:0"),
    ]))
    await send_rich_screen(target, blocks)


async def render_autodel_screen(target: Union[Message, CallbackQuery], uid: int) -> None:
    u = await db.get_user(uid)
    cur = set(parse_json_list(u.get("auto_delete_json")))
    t_rows = []
    btns: List[Dict[str, Any]] = []
    for rk in ("basic", "rare", "epic", "legendary"):
        r = RARITIES[rk]
        on = rk in cur
        t_rows.append([rt_bold(f"{r['ico']} {r['name']}"), "🗑 Автоудаляется" if on else "✅ Сохраняется"])
        btns.append(btn_cb(f"{'🗑' if on else '✅'} {r['name']}", f"eggs:adt:{rk}", style="danger" if on else "success"))

    blocks = [
        blk_paragraph(rt_bold("🗑 НАСТРОЙКА AUTO-DELETE")),
        blk_paragraph(rt_italic("Mythical, Exclusive, Huge и ✨ Shiny НИКОГДА не автоудаляются!")),
        blk_table(t_rows, headers=["Редкость", "Статус"]),
        blk_buttons(btns[:2]),
        blk_buttons(btns[2:]),
        blk_buttons([btn_cb("🔙 К яйцам", "eggs:tab:normal:0", style="primary")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🥚 Яйца")
@router.message(Command("eggs"))
async def msg_eggs(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_eggs_list(m, m.from_user.id, "normal", 0)


@router.callback_query(F.data.startswith("eggs:tab:"))
async def cb_eggs_tab(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, tab, p_s = cb.data.split(":")
    await render_eggs_list(cb, cb.from_user.id, tab, int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("eggs:v:"))
async def cb_eggs_view(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, eid, g_s, p_s = cb.data.split(":")
    await render_egg_detail(cb, cb.from_user.id, eid, g_s == "1", int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("eggs:hatch:"))
async def cb_eggs_hatch(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    parts = cb.data.split(":")
    eid, g_s, qty = parts[2], parts[3], int(parts[4])
    back_p = int(parts[5]) if len(parts) > 5 else 0
    ok, msg, res = await hatch_egg(cb.from_user.id, eid, g_s == "1", qty)
    if not ok:
        await cb.answer(msg, show_alert=True)
        return
    if eid == "limited_exclusive":
        got = ", ".join(f"{PETS[x['pet_id']]['ico']}{PETS[x['pet_id']]['name']}" for x in res["results"])
        await cb.answer(f"🩷 Выпало: {got}"[:190], show_alert=True)
        await render_eggs_list(cb, cb.from_user.id, "limited", 0)
        return
    await render_egg_detail(cb, cb.from_user.id, eid, g_s == "1", back_p, hatch_summary=res)
    await cb.answer("👑 HUGE DROP!" if res.get("huges") else msg, show_alert=bool(res.get("huges")))


@router.callback_query(F.data == "eggs:autodel")
async def cb_eggs_autodel(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_autodel_screen(cb, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data.startswith("eggs:adt:"))
async def cb_eggs_adt(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    rk = cb.data.split(":")[2]
    u = await db.get_user(cb.from_user.id)
    cur = set(parse_json_list(u.get("auto_delete_json")))
    if rk in cur:
        cur.remove(rk)
    else:
        cur.add(rk)
    await db.update_user(cb.from_user.id, auto_delete_json=json.dumps(sorted(cur)))
    await render_autodel_screen(cb, cb.from_user.id)
    await cb.answer("Сохранено!")

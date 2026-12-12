"""Инвентарь питомцев, Equip Best, Замок, Массовое удаление слабых и Pet Collection (Индекс)."""

from __future__ import annotations

from typing import Any, Dict, List, Union

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from data_spawn import COLLECTION_MILESTONES, PETS, RARITIES, TIERS, fmt_num
from database import db
from engine import calc_best_regular_power, calc_pet_power, calc_team_power, equip_best_team, fmt_pet_name, get_player_bonuses, touch_player
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, rt_italic, send_rich_screen

router = Router()


async def render_inventory(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    team_pwr, best_reg = calc_team_power(all_pets, bon["dmg_mult"])

    all_pets.sort(key=lambda p: (int(p["equipped"]), calc_pet_power(p, best_reg)), reverse=True)
    per = 7
    tp = max(1, (len(all_pets) + per - 1) // per)
    page = max(0, min(page, tp - 1))
    chunk = all_pets[page * per : (page + 1) * per]

    t_rows = []
    p_btns: List[Dict[str, Any]] = []
    btn_rows: List[Dict[str, Any]] = []
    for p in chunk:
        pw = calc_pet_power(p, best_reg)
        st = "✅ Надет" if int(p["equipped"]) else ("🔒" if int(p["is_locked"]) else "—")
        t_rows.append([rt_bold(fmt_pet_name(p)), (f"⚡ {fmt_num(pw)}", "right"), st])
        p_btns.append(btn_cb(f"{'✅' if p['equipped'] else ''}{PETS[p['pet_id']]['ico']} {PETS[p['pet_id']]['name'][:10]}", f"inv:v:{p['id']}:{page}"))
        if len(p_btns) == 3:
            btn_rows.append(blk_buttons(p_btns))
            p_btns = []
    if p_btns:
        btn_rows.append(blk_buttons(p_btns))
    if not t_rows:
        t_rows.append(["Пусто", "—", "—"])

    blocks: List[Dict[str, Any]] = [
        blk_paragraph(rt_bold(f"🐾 ИНВЕНТАРЬ ({len(all_pets)}/{bon['inv_cap']})")),
        blk_paragraph(f"⚡ Сила команды: {fmt_num(team_pwr)} ({sum(1 for p in all_pets if p['equipped'])}/{bon['equip_slots']} слотов)"),
        blk_table(t_rows, headers=["Питомец", "Сила", "Статус"]),
        *btn_rows,
    ]
    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"inv:p:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"inv:p:{page + 1}"))
    blocks.append(blk_buttons(nav))
    blocks.append(blk_buttons([
        btn_cb("⚡ Equip Best", "inv:best", style="success"),
        btn_cb("🗑 Удалить слабых", "inv:delweak", style="danger"),
        btn_cb("📖 Индекс", "idx:0", style="primary"),
    ]))
    await send_rich_screen(target, blocks)


async def render_pet_detail(target: Union[Message, CallbackQuery], uid: int, inst_id: int, back_page: int) -> None:
    p = await db.get_pet(uid, inst_id)
    if not p:
        await render_inventory(target, uid, back_page)
        return
    all_pets = await db.get_pets(uid)
    best_reg = calc_best_regular_power(all_pets)
    pw = calc_pet_power(p, best_reg)
    meta = PETS[p["pet_id"]]
    rar = RARITIES[meta["rar"]]
    tier = TIERS[p["tier"]]

    rows = [
        [rt_bold("🐾 Питомец"), fmt_pet_name(p)],
        [rt_bold("🌟 Редкость / Вариант"), f"{rar['ico']} {rar['name']} • {tier['ico']} {tier['name']}"],
        [rt_bold("⚡ Сила"), fmt_num(pw) + (" (Best Friend!)" if meta["rar"] in ("huge", "exclusive") else "")],
        [rt_bold("🛡 Статус"), f"{'✅ В команде' if p['equipped'] else 'В инвентаре'} • {'🔒 Замок' if p['is_locked'] else 'Открыт'}"],
    ]
    if meta["rar"] in ("huge", "exclusive"):
        ex = await db.get_exist_count(p["pet_id"], p["tier"])
        rows.append([rt_bold("🌍 Тираж (Exist)"), f"Exist: {ex:,} (Ваш: #{int(p['serial_num']):04d})"])

    act_btns = [
        btn_cb("➖ Снять" if p["equipped"] else "✅ Надеть", f"inv:eq:{inst_id}:{back_page}", style="primary"),
        btn_cb("🔓 Снять 🔒" if p["is_locked"] else "🔒 Замок", f"inv:lck:{inst_id}:{back_page}"),
    ]
    if not p["equipped"] and not p["is_locked"]:
        act_btns.append(btn_cb("🗑 Удалить", f"inv:del:{inst_id}:{back_page}", style="danger"))

    blocks = [
        blk_paragraph(rt_bold("🔍 КАРТОЧКА ПИТОМЦА")),
        blk_table(rows),
        blk_buttons(act_btns),
        blk_buttons([btn_cb("🔙 В Инвентарь", f"inv:p:{back_page}")]),
    ]
    await send_rich_screen(target, blocks)


async def render_collection_screen(target: Union[Message, CallbackQuery], uid: int, page: int = 0) -> None:
    entries = await db.get_collection_entries(uid)
    total_cnt = len(entries)
    all_pids = list(PETS.keys())
    per = 10
    tp = max(1, (len(all_pids) + per - 1) // per)
    page = max(0, min(page, tp - 1))

    t_rows = []
    for pid in all_pids[page * per : (page + 1) * per]:
        m = PETS[pid]
        has_n = f"{pid}:normal" in entries
        has_g = f"{pid}:golden" in entries
        has_r = f"{pid}:rainbow" in entries
        marks = f"{'✅' if has_n else '⬜'} {'🌟' if has_g else '⬜'} {'🌈' if has_r else '⬜'}"
        t_rows.append([rt_bold(f"{RARITIES[m['rar']]['ico']}{m['ico']} {m['name']}"), marks])

    m_lines = [f"{'✅' if total_cnt >= need else '🔒'} {need} шт.: {desc}" for need, _, desc in COLLECTION_MILESTONES]
    nav: List[Dict[str, Any]] = []
    if page > 0:
        nav.append(btn_cb("⬅️", f"idx:{page - 1}"))
    nav.append(btn_cb(f"{page + 1}/{tp}", "noop"))
    if page < tp - 1:
        nav.append(btn_cb("➡️", f"idx:{page + 1}"))

    blocks = [
        blk_paragraph(rt_bold(f"📖 PET COLLECTION (Открыто: {total_cnt} записей)")),
        blk_paragraph(rt_italic(" • ".join(m_lines))),
        blk_table(t_rows, headers=["Питомец", "Обыч / Gold / RB"]),
        blk_buttons(nav),
        blk_buttons([btn_cb("🐾 В Инвентарь", "inv:p:0", style="primary")]),
    ]
    await send_rich_screen(target, blocks)


@router.message(F.text == "🐾 Инвентарь")
@router.message(Command("inv", "pets"))
async def msg_inv(m: Message, state: FSMContext) -> None:
    await state.clear()
    touch_player(m.from_user.id)
    await db.ensure_user(m.from_user.id, m.from_user.username or "", m.from_user.full_name or "")
    await render_inventory(m, m.from_user.id, 0)


@router.callback_query(F.data.startswith("inv:p:"))
async def cb_inv_p(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_inventory(cb, cb.from_user.id, int(cb.data.split(":")[2]))
    await cb.answer()


@router.callback_query(F.data == "inv:best")
async def cb_inv_best(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    cnt, pwr = await equip_best_team(cb.from_user.id)
    await cb.answer(f"⚡ Надеты лучшие {cnt} петов! Сила: {fmt_num(pwr)}", show_alert=False)
    await render_inventory(cb, cb.from_user.id, 0)


@router.callback_query(F.data == "inv:delweak")
async def cb_inv_delweak(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    uid = cb.from_user.id
    all_pets = await db.get_pets(uid)
    to_del = [
        int(p["id"]) for p in all_pets
        if int(p["equipped"]) == 0
        and int(p["is_locked"]) == 0
        and int(p["is_shiny"]) == 0
        and PETS.get(p["pet_id"], {}).get("rar") in ("basic", "rare", "epic")
    ]
    if not to_del:
        await cb.answer("Нет лишних Basic/Rare/Epic петов для удаления.", show_alert=True)
        return
    cnt = await db.delete_pets(uid, to_del)
    await cb.answer(f"🗑 Удалено {cnt} слабых петов! (Надетые, 🔒, ✨, Leg+ сохранены)", show_alert=True)
    await render_inventory(cb, uid, 0)


@router.callback_query(F.data.startswith("inv:v:"))
async def cb_inv_v(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, p_s = cb.data.split(":")
    await render_pet_detail(cb, cb.from_user.id, int(iid_s), int(p_s))
    await cb.answer()


@router.callback_query(F.data.startswith("inv:lck:"))
async def cb_inv_lck(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, p_s = cb.data.split(":")
    ok, val = await db.toggle_pet_lock(cb.from_user.id, int(iid_s))
    await cb.answer("🔒 Замок включён!" if val else "🔓 Замок снят." if ok else "Не найден.")
    await render_pet_detail(cb, cb.from_user.id, int(iid_s), int(p_s))


@router.callback_query(F.data.startswith("inv:eq:"))
async def cb_inv_eq(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, p_s = cb.data.split(":")
    uid, iid = cb.from_user.id, int(iid_s)
    u = await db.get_user(uid)
    all_pets = await db.get_pets(uid)
    col_cnt = len(await db.get_collection_entries(uid))
    bon = get_player_bonuses(u, await db.get_boosts(uid), col_cnt)
    eq_ids = [int(p["id"]) for p in all_pets if int(p["equipped"]) == 1]
    if iid in eq_ids:
        eq_ids.remove(iid)
    else:
        if len(eq_ids) >= bon["equip_slots"]:
            await cb.answer(f"Все слоты заняты ({bon['equip_slots']}/{bon['equip_slots']})! Снимите кого-то или нажмите Equip Best.", show_alert=True)
            return
        eq_ids.append(iid)
    await db.set_equipped_ids(uid, eq_ids)
    await render_pet_detail(cb, uid, iid, int(p_s))
    await cb.answer("Команда обновлена!")


@router.callback_query(F.data.startswith("inv:del:"))
async def cb_inv_del(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    _, _, iid_s, p_s = cb.data.split(":")
    cnt = await db.delete_pets(cb.from_user.id, [int(iid_s)])
    await cb.answer("🗑 Питомец удалён." if cnt else "Нельзя удалить надетого или под 🔒 замком!", show_alert=not cnt)
    await render_inventory(cb, cb.from_user.id, int(p_s))


@router.callback_query(F.data.startswith("idx:"))
async def cb_idx(cb: CallbackQuery) -> None:
    touch_player(cb.from_user.id)
    await render_collection_screen(cb, cb.from_user.id, int(cb.data.split(":")[1]))
    await cb.answer()

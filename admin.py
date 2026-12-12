"""Скрытая Админ-панель PSX v1.0 (доступна СТРОГО OWNER_ID и назначенным админам)."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, List, Union

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import config
from data_spawn import LIMITED_HUGE_IDS, PETS, fmt_left, fmt_num
from database import db
from engine import get_playing_count, get_server_boosts
from rich_ui import blk_buttons, blk_paragraph, blk_table, btn_cb, rt_bold, send_rich_screen

router = Router()


class AdminFSM(StatesGroup):
    find_user = State()
    new_promo = State()
    broadcast = State()


async def render_admin_home(target: Union[Message, CallbackQuery]) -> None:
    st = await db.get_global_stats()
    srv = get_server_boosts()
    now = int(time.time())
    lim_on = db.cfg_int("lim_egg_active") == 1 and db.cfg_int("lim_egg_until") > now
    stk_on = db.cfg_int("stock_huge_active") == 1 and db.cfg_int("stock_huge_left") > 0

    blocks = [
        blk_paragraph(rt_bold("⚙️ АДМИН-ПАНЕЛЬ PSX v1.0")),
        blk_table([
            [rt_bold("🟢 Playing (10м) / 👁 Visits"), f"{get_playing_count()}  •  {db.cfg_int('visits'):,}"],
            [rt_bold("👥 Игроки / 🐾 Петы / 👑 Huge"), f"{st['users']} • {st['pets']} • {st['huges']}"],
            [rt_bold("🔥 Серверные бусты"), f"🍀x{srv['luck']:g} • 💰x{srv['coins']:g} • 💎x{srv['gems']:g}"],
            [rt_bold("🩷 Limited Egg"), f"🟢 {fmt_left(db.cfg_int('lim_egg_until') - now)}" if lim_on else "⚪️ Выкл"],
            [rt_bold("⏳ Stock Huge"), f"🟢 {db.cfg_int('stock_huge_left')}/{db.cfg_int('stock_huge_total')}" if stk_on else "⚪️ Выкл"],
        ]),
        blk_buttons([
            btn_cb("⚡ Серверные бусты", "adm:boosts", style="danger"),
            btn_cb("🩷 Limited Egg", "adm:limegg", style="primary"),
        ]),
        blk_buttons([
            btn_cb("⏳ Тиражный Huge", "adm:stock", style="success"),
            btn_cb("👥 Игрок (выдача)", "adm:ufind"),
        ]),
        blk_buttons([
            btn_cb("🎟 Промокод (+)", "adm:promo"),
            btn_cb("📢 Рассылка", "adm:bc"),
        ]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_boosts(target: Union[Message, CallbackQuery]) -> None:
    srv = get_server_boosts()
    blocks = [
        blk_paragraph(rt_bold("⚡ СЕРВЕРНЫЕ БУСТЫ (30 МИН)")),
        blk_table([
            [rt_bold("🍀 Luck"), f"x{srv['luck']:g} ({fmt_left(srv['luck_left'])})" if srv["luck"] > 1 else "выкл"],
            [rt_bold("💰 Coins"), f"x{srv['coins']:g} ({fmt_left(srv['coins_left'])})" if srv["coins"] > 1 else "выкл"],
            [rt_bold("💎 Gems"), f"x{srv['gems']:g} ({fmt_left(srv['gems_left'])})" if srv["gems"] > 1 else "выкл"],
        ]),
        blk_buttons([
            btn_cb("🍀 x2 Luck", "adm:sb:luck:2", style="success"),
            btn_cb("🍀 x5 Luck", "adm:sb:luck:5", style="danger"),
            btn_cb("💰 x2 Coins", "adm:sb:coins:2", style="primary"),
        ]),
        blk_buttons([
            btn_cb("💎 x2 Gems", "adm:sb:gems:2", style="primary"),
            btn_cb("⚡ КОМБО ВСЁ x3", "adm:sb:all:3", style="danger"),
            btn_cb("⏹ Сброс", "adm:sb:clear:0"),
        ]),
        blk_buttons([btn_cb("🔙 В Админку", "adm:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_limegg(target: Union[Message, CallbackQuery]) -> None:
    now = int(time.time())
    active = db.cfg_int("lim_egg_active") == 1 and db.cfg_int("lim_egg_until") > now
    h_id = db.cfg_str("lim_egg_huge")
    h_name = PETS.get(h_id, {}).get("name", h_id)
    blocks = [
        blk_paragraph(rt_bold("🩷 ЛИМИТИРОВАННОЕ EXCLUSIVE EGG")),
        blk_table([
            [rt_bold("Статус"), f"🟢 Активно ({fmt_left(db.cfg_int('lim_egg_until') - now)})" if active else "⚪️ Выключено"],
            [rt_bold("Главный Huge"), f"👑 {h_name}"],
            [rt_bold("Цена"), f"{fmt_num(db.cfg_int('lim_egg_price'))} 💎"],
        ]),
        blk_buttons([
            btn_cb("🦄 Pegasus", "adm:leh:huge_pegasus"),
            btn_cb("🎃 Pumpkin", "adm:leh:huge_pumpkin_cat"),
            btn_cb("🎅 Festive", "adm:leh:huge_festive_cat"),
        ]),
        blk_buttons([
            btn_cb("10K💎", "adm:lep:10000"),
            btn_cb("25K💎", "adm:lep:25000"),
            btn_cb("50K💎", "adm:lep:50000"),
        ]),
        blk_buttons([
            btn_cb("▶️ Включить на 24ч", "adm:lego:24", style="success"),
            btn_cb("▶️ На 7 дней", "adm:lego:168", style="primary"),
            btn_cb("⏹ Закрыть", "adm:lestop", style="danger"),
        ]),
        blk_buttons([btn_cb("🔙 В Админку", "adm:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_stock(target: Union[Message, CallbackQuery]) -> None:
    active = db.cfg_int("stock_huge_active") == 1 and db.cfg_int("stock_huge_left") > 0
    hid = db.cfg_str("stock_huge_id")
    hname = PETS.get(hid, {}).get("name", hid)
    blocks = [
        blk_paragraph(rt_bold("⏳ ТИРАЖНЫЙ ИВЕНТ-ХУГ (LIMITED STOCK)")),
        blk_paragraph("Пока тираж не разобран, этот Huge может выпасть из ЛЮБОГО яйца с шансом 0.15%!"),
        blk_table([
            [rt_bold("Статус"), f"🟢 {db.cfg_int('stock_huge_left')}/{db.cfg_int('stock_huge_total')} ост." if active else "⚪️ Выкл"],
            [rt_bold("Huge"), f"👑 {hname}"],
        ]),
        blk_buttons([
            btn_cb("🎅 Festive (25 шт)", "adm:stgo:huge_festive_cat:25", style="success"),
            btn_cb("🎃 Pumpkin (15 шт)", "adm:stgo:huge_pumpkin_cat:15", style="primary"),
            btn_cb("🦄 Pegasus (10 шт)", "adm:stgo:huge_pegasus:10", style="danger"),
        ]),
        blk_buttons([btn_cb("⏹ Остановить тираж", "adm:ststop"), btn_cb("🔙 В Админку", "adm:home")]),
    ]
    await send_rich_screen(target, blocks)


async def render_adm_user(target: Union[Message, CallbackQuery], tuid: int, is_owner: bool) -> None:
    u = await db.get_user(tuid)
    if not u:
        await send_rich_screen(target, [blk_paragraph("❌ Игрок не найден."), blk_buttons([btn_cb("🔙 В Админку", "adm:home")])])
        return
    blocks = [
        blk_paragraph(rt_bold(f"👤 ИГРОК: {u['full_name']} (ID {tuid})")),
        blk_table([
            [rt_bold("💰 / 💎"), f"{fmt_num(u['coins'])} 💰  •  {fmt_num(u['diamonds'])} 💎"],
            [rt_bold("Статус"), f"{'⚙️ Админ' if u['is_admin'] else 'Игрок'} • {'🚫 Бан' if u['is_banned'] else '🟢 Активен'}"],
        ]),
        blk_buttons([
            btn_cb("+1M 💰", f"adm:ug:{tuid}:coins:1000000", style="success"),
            btn_cb("+100M 💰", f"adm:ug:{tuid}:coins:100000000", style="success"),
            btn_cb("+50K 💎", f"adm:ug:{tuid}:gems:50000", style="primary"),
        ]),
        blk_buttons([
            btn_cb("👑 Huge Cat", f"adm:upet:{tuid}:huge_cat", style="danger"),
            btn_cb("🌋 Huge Hell Rock", f"adm:upet:{tuid}:huge_hell_rock", style="danger"),
            btn_cb("🦄 Huge Pegasus", f"adm:upet:{tuid}:huge_pegasus", style="primary"),
        ]),
    ]
    ctrl = [btn_cb("🟢 Разбан" if u["is_banned"] else "🚫 Бан", f"adm:uban:{tuid}", style="danger")]
    if is_owner and tuid != config.OWNER_ID:
        ctrl.append(btn_cb("➖ Снять админа" if u["is_admin"] else "⚙️ Дать админа", f"adm:uadm:{tuid}", style="primary"))
    ctrl.append(btn_cb("🔙 В Админку", "adm:home"))
    blocks.append(blk_buttons(ctrl))
    await send_rich_screen(target, blocks)


@router.message(F.text == "⚙️ Админка")
@router.message(Command("admin"))
async def msg_admin(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    await render_admin_home(m)


@router.callback_query(F.data == "adm:home")
async def cb_adm_home(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_admin_home(cb)
    await cb.answer()


@router.callback_query(F.data == "adm:boosts")
async def cb_adm_boosts(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_boosts(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:sb:"))
async def cb_adm_sb(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, kind, val = cb.data.split(":")
    until = int(time.time()) + 30 * 60
    if kind == "clear":
        for k in ("srv_luck_until", "srv_coins_until", "srv_gems_until"):
            await db.set_setting(k, 0)
    elif kind == "all":
        for k in ("luck", "coins", "gems"):
            await db.set_setting(f"srv_{k}_mult", val)
            await db.set_setting(f"srv_{k}_until", until)
    else:
        await db.set_setting(f"srv_{kind}_mult", val)
        await db.set_setting(f"srv_{kind}_until", until)
    await cb.answer("⚡ Серверные бусты обновлены!")
    await render_adm_boosts(cb)


@router.callback_query(F.data == "adm:limegg")
async def cb_adm_limegg(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_limegg(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:leh:"))
async def cb_adm_leh(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("lim_egg_huge", cb.data.split(":")[2])
    await render_adm_limegg(cb)
    await cb.answer("Huge выбран!")


@router.callback_query(F.data.startswith("adm:lep:"))
async def cb_adm_lep(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("lim_egg_price", cb.data.split(":")[2])
    await render_adm_limegg(cb)
    await cb.answer("Цена обновлена!")


@router.callback_query(F.data.startswith("adm:lego:"))
async def cb_adm_lego(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    hrs = int(cb.data.split(":")[2])
    await db.set_setting("lim_egg_active", 1)
    await db.set_setting("lim_egg_until", int(time.time()) + hrs * 3600)
    await cb.answer(f"🩷 Limited Egg открыто на {hrs}ч!", show_alert=True)
    await render_adm_limegg(cb)


@router.callback_query(F.data == "adm:lestop")
async def cb_adm_lestop(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("lim_egg_active", 0)
    await db.set_setting("lim_egg_until", 0)
    await cb.answer("⏹ Limited Egg закрыто.")
    await render_adm_limegg(cb)


@router.callback_query(F.data == "adm:stock")
async def cb_adm_stock(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await render_adm_stock(cb)
    await cb.answer()


@router.callback_query(F.data.startswith("adm:stgo:"))
async def cb_adm_stgo(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, hid, qty = cb.data.split(":")
    await db.set_setting("stock_huge_active", 1)
    await db.set_setting("stock_huge_id", hid)
    await db.set_setting("stock_huge_total", qty)
    await db.set_setting("stock_huge_left", qty)
    await cb.answer(f"⏳ Тиражный {PETS[hid]['name']} ({qty} шт.) запущен!", show_alert=True)
    await render_adm_stock(cb)


@router.callback_query(F.data == "adm:ststop")
async def cb_adm_ststop(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await db.set_setting("stock_huge_active", 0)
    await cb.answer("⏹ Тираж остановлен.")
    await render_adm_stock(cb)


@router.callback_query(F.data == "adm:ufind")
async def cb_adm_ufind(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.find_user)
    await cb.message.answer("🔍 Введите <code>user_id</code> или <code>@username</code> игрока:", parse_mode="HTML")
    await cb.answer()


@router.message(AdminFSM.find_user)
async def fsm_adm_ufind(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    u = await db.find_user(m.text or "")
    if not u:
        await m.answer("❌ Игрок не найден.")
        return
    await render_adm_user(m, int(u["user_id"]), m.from_user.id == config.OWNER_ID)


@router.callback_query(F.data.startswith("adm:ug:"))
async def cb_adm_ug(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, uid_s, cur, val_s = cb.data.split(":")
    tuid, val = int(uid_s), int(val_s)
    if cur == "coins":
        await db.add_currency(tuid, coins=val)
    else:
        await db.add_currency(tuid, diamonds=val)
    await cb.answer("✅ Выдано!")
    await render_adm_user(cb, tuid, cb.from_user.id == config.OWNER_ID)


@router.callback_query(F.data.startswith("adm:upet:"))
async def cb_adm_upet(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    _, _, uid_s, pid = cb.data.split(":")
    tuid = int(uid_s)
    _, sn = await db.add_pet(tuid, pid, "normal")
    await cb.answer(f"👑 Выдан {PETS[pid]['name']} #{sn:04d}!", show_alert=True)
    await render_adm_user(cb, tuid, cb.from_user.id == config.OWNER_ID)


@router.callback_query(F.data.startswith("adm:uban:"))
async def cb_adm_uban(cb: CallbackQuery) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    tuid = int(cb.data.split(":")[2])
    u = await db.get_user(tuid)
    if u:
        await db.update_user(tuid, is_banned=0 if u["is_banned"] else 1)
    await render_adm_user(cb, tuid, cb.from_user.id == config.OWNER_ID)
    await cb.answer("Статус бана обновлён.")


@router.callback_query(F.data.startswith("adm:uadm:"))
async def cb_adm_uadm(cb: CallbackQuery) -> None:
    if cb.from_user.id != config.OWNER_ID:
        await cb.answer("Назначать админов может только Владелец!", show_alert=True)
        return
    tuid = int(cb.data.split(":")[2])
    u = await db.get_user(tuid)
    if u:
        await db.update_user(tuid, is_admin=0 if u["is_admin"] else 1)
    await render_adm_user(cb, tuid, True)
    await cb.answer("Права обновлены!")


@router.callback_query(F.data == "adm:promo")
async def cb_adm_promo(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.new_promo)
    await cb.message.answer(
        "🎟 Введите через пробел: <code>КОД ВАЛЮТА СУММА ЛИМИТ</code>\n"
        "Пример: <code>PSX2026 diamonds 5000 100</code> (валюта: <code>coins</code> или <code>diamonds</code>, лимит <code>0</code> = безлимит).",
        parse_mode="HTML",
    )
    await cb.answer()


@router.message(AdminFSM.new_promo)
async def fsm_adm_promo(m: Message, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    parts = (m.text or "").split()
    try:
        code = parts[0].upper()
        kind = "coins" if parts[1].lower() == "coins" else "diamonds"
        val = int(parts[2])
        lim = int(parts[3]) if len(parts) > 3 else 0
    except Exception:
        await m.answer("❌ Неверный формат. Пример: <code>PSX2026 diamonds 5000 0</code>", parse_mode="HTML")
        return
    await db.create_promo(code, kind, val, lim)
    await m.answer(f"✅ Промокод <b>{code}</b> ({fmt_num(val)} {kind}) создан!", parse_mode="HTML")
    await render_admin_home(m)


@router.callback_query(F.data == "adm:bc")
async def cb_adm_bc(cb: CallbackQuery, state: FSMContext) -> None:
    if not await db.is_admin(cb.from_user.id):
        return
    await state.set_state(AdminFSM.broadcast)
    await cb.message.answer("📢 Введите текст рассылки всем игрокам:")
    await cb.answer()


@router.message(AdminFSM.broadcast)
async def fsm_adm_bc(m: Message, bot: Bot, state: FSMContext) -> None:
    if not await db.is_admin(m.from_user.id):
        return
    await state.clear()
    txt = (m.text or "").strip()
    if not txt:
        return
    uids = await db.get_all_active_uids()
    ok = 0
    for uid in uids:
        try:
            await bot.send_message(uid, f"📢 <b>ОБЪЯВЛЕНИЕ PSX:</b>\n\n{txt}", parse_mode="HTML")
            ok += 1
            await asyncio.sleep(0.03)
        except Exception:
            pass
    await m.answer(f"✅ Доставлено: {ok}/{len(uids)} игрокам!")

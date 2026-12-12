"""
Модуль красивого интерфейса для Telegram Bot API 10.3+:
  • Нативные таблицы (`type: "table"`) с рамками прямо внутри сообщения
  • Капсульные цветные кнопки (`type: "buttons"`) внутри сообщения
  • Автоматический безопасный фоллбэк на HTML + InlineKeyboardMarkup, если API/клиент отклонит Rich-блок.
"""

from __future__ import annotations

import html
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import aiohttp
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup

import config

logger = logging.getLogger("psx.rich_ui")

_SESSION: Optional[aiohttp.ClientSession] = None


async def get_http_session() -> aiohttp.ClientSession:
    global _SESSION
    if _SESSION is None or _SESSION.closed:
        _SESSION = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
    return _SESSION


async def close_http_session() -> None:
    global _SESSION
    if _SESSION is not None and not _SESSION.closed:
        await _SESSION.close()
    _SESSION = None


# -------------------- КОНСТРУКТОРЫ RICH-БЛОКОВ --------------------

def rt_bold(text: Any) -> Dict[str, str]:
    return {"type": "bold", "text": str(text)}


def rt_italic(text: Any) -> Dict[str, str]:
    return {"type": "italic", "text": str(text)}


def rt_code(text: Any) -> Dict[str, str]:
    return {"type": "code", "text": str(text)}


def blk_paragraph(*parts: Any) -> Dict[str, Any]:
    """Абзац текста (принимает строки и dict-узлы rt_bold/rt_italic/rt_code)."""
    nodes: List[Any] = []
    for p in parts:
        if p is None or p == "":
            continue
        nodes.append(p if isinstance(p, dict) else str(p))
    return {"type": "paragraph", "text": nodes or [" "]}


def blk_table(
    rows: Sequence[Sequence[Tuple[Any, str]]],
    headers: Optional[Sequence[str]] = None,
    *,
    bordered: bool = True,
    compact: bool = True,
    striped: bool = False,
) -> Dict[str, Any]:
    """
    Нативная таблица (InputRichBlockTable).
    rows: список строк; каждая ячейка — либо (значение, align), либо просто значение.
    """
    cells: List[List[Dict[str, Any]]] = []
    if headers:
        cells.append([
            {
                "text": rt_bold(h),
                "align": "left",
                "valign": "middle",
                "is_header": True,
            }
            for h in headers
        ])
    for row in rows:
        c_row: List[Dict[str, Any]] = []
        for cell in row:
            if isinstance(cell, tuple) and len(cell) == 2 and cell[1] in ("left", "center", "right"):
                val, align = cell
            else:
                val, align = cell, "left"
            c_row.append({
                "text": val if isinstance(val, dict) else str(val),
                "align": align,
                "valign": "middle",
            })
        cells.append(c_row)
    return {
        "type": "table",
        "is_bordered": bordered,
        "is_compact": compact,
        "is_striped": striped,
        "cells": cells,
    }


def btn_cb(text: str, callback_data: str, style: Optional[str] = None) -> Dict[str, Any]:
    """Кнопка внутри сообщения (style: 'primary' | 'success' | 'danger' | 'link' | None)."""
    d: Dict[str, Any] = {"text": text, "callback_data": callback_data}
    if style:
        d["style"] = style
    return d


def btn_url(text: str, url: str, style: Optional[str] = "primary") -> Dict[str, Any]:
    d: Dict[str, Any] = {"text": text, "url": url}
    if style:
        d["style"] = style
    return d


def blk_buttons(buttons: Sequence[Dict[str, Any]], align: str = "center") -> Dict[str, Any]:
    """Ряд капсульных кнопок внутри сообщения (1..8 шт., для мобилок лучше 1..3)."""
    return {
        "type": "buttons",
        "align": align,
        "buttons": list(buttons)[:8],
    }


# -------------------- КОНВЕРТЕР В СТАНДАРТНЫЙ HTML (АВТО-ФОЛЛБЭК) --------------------

def _rt_to_html(node: Any) -> str:
    if isinstance(node, list):
        return "".join(_rt_to_html(x) for x in node)
    if isinstance(node, dict):
        t = node.get("type", "")
        txt = html.escape(str(node.get("text", "")))
        if t == "bold":
            return f"<b>{txt}</b>"
        if t == "italic":
            return f"<i>{txt}</i>"
        if t == "code":
            return f"<code>{txt}</code>"
        return txt
    return html.escape(str(node))


def blocks_to_fallback(blocks: Sequence[Dict[str, Any]]) -> Tuple[str, Optional[InlineKeyboardMarkup]]:
    """Преобразует Rich-блоки в обычный HTML + InlineKeyboardMarkup на случай фоллбэка."""
    lines: List[str] = []
    kb_rows: List[List[InlineKeyboardButton]] = []

    for blk in blocks:
        btype = blk.get("type")
        if btype == "paragraph":
            lines.append(_rt_to_html(blk.get("text", "")))
        elif btype == "table":
            cells = blk.get("cells") or []
            if lines:
                lines.append("━━━━━━━━━━━━━━━━━━")
            for r_idx, row in enumerate(cells):
                parts = [_rt_to_html(c.get("text", "")) for c in row]
                if len(parts) == 2 and not row[0].get("is_header"):
                    lines.append(f"• {parts[0]}: {parts[1]}")
                else:
                    lines.append(" | ".join(parts))
                if r_idx == 0 and row and row[0].get("is_header"):
                    lines.append("──────────────────")
            lines.append("━━━━━━━━━━━━━━━━━━")
        elif btype == "buttons":
            row_btns: List[InlineKeyboardButton] = []
            for b in blk.get("buttons") or []:
                if b.get("url"):
                    row_btns.append(InlineKeyboardButton(text=str(b["text"]), url=str(b["url"])))
                elif b.get("callback_data"):
                    row_btns.append(InlineKeyboardButton(text=str(b["text"]), callback_data=str(b["callback_data"])))
            if row_btns:
                kb_rows.append(row_btns)

    text = "\n".join(lines).strip() or "🐾 Pet Simulator X"
    markup = InlineKeyboardMarkup(inline_keyboard=kb_rows) if kb_rows else None
    return text[:4096], markup


# -------------------- ПРЯМЫЕ ВЫЗОВЫ TELEGRAM BOT API 10.3+ --------------------

async def _api_post(method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/{method}"
    session = await get_http_session()
    try:
        async with session.post(url, json=payload) as resp:
            return await resp.json()
    except Exception as exc:
        return {"ok": False, "description": str(exc)}


def _serialize_reply_kb(reply_kb: Optional[ReplyKeyboardMarkup]) -> Optional[Dict[str, Any]]:
    if reply_kb is None:
        return None
    return reply_kb.model_dump(exclude_none=True)


async def send_rich_screen(
    target: Union[Message, CallbackQuery],
    blocks: Sequence[Dict[str, Any]],
    *,
    reply_kb: Optional[ReplyKeyboardMarkup] = None,
    force_new: bool = False,
) -> None:
    """
    Универсальная отрисовка экрана:
      • На CallbackQuery редактирует сообщение на месте через `editMessageText` с `rich_message`.
      • На Message отправляет новое через `sendRichMessage` (поддерживает и нижний ReplyKeyboardMarkup!).
      • Если Telegram вернул ошибку на Rich-сообщение — прозрачно переключается на HTML + InlineKeyboard.
    """
    blocks_list = list(blocks)
    use_rich = config.USE_RICH_MESSAGES and bool(config.BOT_TOKEN)

    # --- 1. Редактирование существующего сообщения по CallbackQuery ---
    if isinstance(target, CallbackQuery) and target.message and not force_new:
        chat_id = target.message.chat.id
        msg_id = target.message.message_id

        if use_rich:
            res = await _api_post(
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "rich_message": {"blocks": blocks_list},
                },
            )
            if res.get("ok"):
                return
            desc = str(res.get("description") or "").lower()
            if "message is not modified" in desc:
                return
            # Если редактируемое сообщение было не Rich — пробуем отправить свежее Rich-сообщение
            res2 = await _api_post(
                "sendRichMessage",
                {
                    "chat_id": chat_id,
                    "rich_message": {"blocks": blocks_list},
                },
            )
            if res2.get("ok"):
                try:
                    await target.message.delete()
                except Exception:
                    pass
                return
            logger.debug("Rich fallback on edit (%s): %s", desc, res2.get("description"))

        # Фоллбэк на обычный HTML
        fb_text, fb_kb = blocks_to_fallback(blocks_list)
        try:
            await target.message.edit_text(fb_text, parse_mode="HTML", reply_markup=fb_kb)
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc).lower():
                await target.message.answer(fb_text, parse_mode="HTML", reply_markup=fb_kb)
        return

    # --- 2. Отправка нового сообщения ---
    msg_obj = target.message if isinstance(target, CallbackQuery) else target
    if not msg_obj:
        return
    chat_id = msg_obj.chat.id

    if use_rich:
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "rich_message": {"blocks": blocks_list},
        }
        if reply_kb is not None:
            payload["reply_markup"] = _serialize_reply_kb(reply_kb)
        res = await _api_post("sendRichMessage", payload)
        if res.get("ok"):
            return
        logger.warning("sendRichMessage fallback: %s", res.get("description"))

    # Фоллбэк на обычный HTML
    fb_text, fb_kb = blocks_to_fallback(blocks_list)
    if reply_kb is not None:
        await msg_obj.answer(fb_text, parse_mode="HTML", reply_markup=reply_kb)
        if fb_kb:
            await msg_obj.answer("👇 Быстрые действия:", reply_markup=fb_kb)
    else:
        await msg_obj.answer(fb_text, parse_mode="HTML", reply_markup=fb_kb)

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo
import hashlib
import json
import re
from typing import Any

from dateutil import parser as dtparser


SWEDEN_TZ = ZoneInfo("Europe/Stockholm")


def parse_dt(value: str) -> datetime:
    dt = dtparser.isoparse(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def iso_z(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def sweden_dt(value: str | datetime) -> datetime:
    dt = value if isinstance(value, datetime) else parse_dt(value)
    return dt.astimezone(SWEDEN_TZ)


def sek(minor: int) -> Decimal:
    return (Decimal(minor) / Decimal(100)).quantize(Decimal("0.01"))


def format_sek(minor: int) -> str:
    value = sek(minor)
    s = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", " ")
    return f"{s} kr"


def parse_sek_input(value: str) -> int:
    """Parse a human entered SEK amount to minor units.

    Accepts common Swedish and English decimal/thousand separators, with or
    without the text "kr". The sign is ignored because a bank credit may be
    displayed as either positive or negative depending on the bank UI.
    """
    text = str(value or "").strip().lower().replace("sek", "").replace("kr", "")
    text = text.replace("\u00a0", "").replace(" ", "")
    if not text:
        raise ValueError("Belopp saknas.")

    text = re.sub(r"[^0-9,\.\-+]", "", text)
    if not text or text in {"-", "+", ".", ","}:
        raise ValueError("Beloppet kunde inte tolkas.")

    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")

    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("Beloppet kunde inte tolkas.") from exc

    return abs(int((amount * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def decimal_qty(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except Exception:
        return Decimal(0)


def rounded_minor(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def safe_filename(value: str) -> str:
    value = value.strip()
    value = re.sub(r"[^A-Za-z0-9._]+", "_", value)
    return value.strip("_") or "report"


def json_bytes(data: Any) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, data: Any) -> None:
    path.write_bytes(json_bytes(data))

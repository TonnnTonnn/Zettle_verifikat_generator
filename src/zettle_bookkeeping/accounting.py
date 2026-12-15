from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from .reconcile import PayoutPackage


@dataclass
class JournalLine:
    account: str
    description: str
    debit_minor: int = 0
    credit_minor: int = 0


def _rate_key(rate: Decimal) -> str:
    normalized = rate.normalize()
    text = format(normalized, "f")
    if text.endswith(".0"):
        text = text[:-2]
    return text


def _signed_line(account: str, description: str, amount_minor: int, positive_side: str) -> JournalLine:
    if positive_side not in {"debit", "credit"}:
        raise ValueError("positive_side must be debit or credit")
    if amount_minor >= 0:
        return JournalLine(
            account=account,
            description=description,
            debit_minor=amount_minor if positive_side == "debit" else 0,
            credit_minor=amount_minor if positive_side == "credit" else 0,
        )
    amount = abs(amount_minor)
    return JournalLine(
        account=account,
        description=description,
        debit_minor=amount if positive_side == "credit" else 0,
        credit_minor=amount if positive_side == "debit" else 0,
    )


def make_journal(package: PayoutPackage, accounts: dict[str, Any]) -> list[JournalLine]:
    lines: list[JournalLine] = []
    bank_account = str(accounts.get("bank_account", ""))
    fee_account = str(accounts.get("fee_account", ""))
    adjustment_account = str(accounts.get("adjustment_account", ""))
    sales_accounts = accounts.get("sales_accounts", {}) or {}
    vat_accounts = accounts.get("vat_accounts", {}) or {}

    bank_amount = -package.payout_minor
    lines.append(_signed_line(bank_account, "Zettle utbetalning till bank", bank_amount, "debit"))

    if package.fee_total_minor:
        fee_expense = -package.fee_total_minor
        lines.append(_signed_line(fee_account, "Zettle betalningsavgifter", fee_expense, "debit"))

    for vat in package.vat_rows:
        key = _rate_key(vat.rate)
        lines.append(
            _signed_line(
                str(sales_accounts.get(key, "")),
                f"Försäljning {key}% moms, exklusive moms",
                vat.net_minor,
                "credit",
            )
        )
        if vat.vat_minor:
            lines.append(
                _signed_line(
                    str(vat_accounts.get(key, "")),
                    f"Utgående moms {key}%",
                    vat.vat_minor,
                    "credit",
                )
            )

    for kind, amount in package.other_finance_by_type.items():
        if amount:
            lines.append(
                _signed_line(
                    adjustment_account,
                    f"Övrig Zettle transaktion: {kind}",
                    amount,
                    "credit",
                )
            )

    return [line for line in lines if line.debit_minor or line.credit_minor]

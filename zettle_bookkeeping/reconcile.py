from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from .utils import decimal_qty, parse_dt, rounded_minor, sweden_dt


@dataclass
class VatRow:
    rate: Decimal
    gross_minor: int = 0
    net_minor: int = 0
    vat_minor: int = 0


@dataclass
class ProductRow:
    name: str
    variant: str
    category: str
    quantity: Decimal = Decimal(0)
    returns: Decimal = Decimal(0)
    gross_minor: int = 0


@dataclass
class CategoryRow:
    category: str
    quantity: Decimal = Decimal(0)
    returns: Decimal = Decimal(0)
    gross_minor: int = 0


@dataclass
class PaymentRow:
    payment_type: str
    amount_minor: int = 0


@dataclass
class PayoutPackage:
    payout: dict[str, Any]
    previous_payout: dict[str, Any] | None
    finance_transactions: list[dict[str, Any]]
    purchases: list[dict[str, Any]]
    matched_payment_uuids: set[str]
    unmatched_payment_uuids: set[str]
    split_tender_purchase_uuids: set[str]
    payment_total_minor: int
    fee_total_minor: int
    other_finance_total_minor: int
    payout_minor: int
    ledger_difference_minor: int
    purchase_total_minor: int
    purchase_vs_payment_difference_minor: int
    vat_rows: list[VatRow] = field(default_factory=list)
    product_rows: list[ProductRow] = field(default_factory=list)
    category_rows: list[CategoryRow] = field(default_factory=list)
    payment_rows: list[PaymentRow] = field(default_factory=list)
    daily_sales: dict[str, int] = field(default_factory=dict)
    other_finance_by_type: dict[str, int] = field(default_factory=dict)

    @property
    def exact(self) -> bool:
        return (
            self.ledger_difference_minor == 0
            and self.purchase_vs_payment_difference_minor == 0
            and not self.unmatched_payment_uuids
            and not self.split_tender_purchase_uuids
        )


@dataclass
class PayoutMatch:
    payout: dict[str, Any]
    date_distance_days: int | None
    exact_date: bool
    exact_amount: bool

    @property
    def uuid(self) -> str:
        return str(self.payout.get("originatingTransactionUuid", ""))


def find_payout_matches(
    transactions: list[dict[str, Any]],
    *,
    bank_date=None,
    bank_amount_minor: int | None = None,
    nearby_days: int = 3,
) -> list[PayoutMatch]:
    """Find negative Zettle PAYOUT entries from a bank date and/or amount.

    Amount matching is exact to the öre. If a date is supplied, exact-date
    results are preferred. Only when there are no exact-date results are
    payouts within nearby_days returned, allowing for a bank posting date that
    differs from the Zettle payout date. The caller must resolve ambiguity.
    """
    if bank_date is None and bank_amount_minor is None:
        raise ValueError("Ange datum, belopp eller båda.")

    payouts = [p for p in find_payouts(transactions) if tx_amount(p) < 0]
    if bank_amount_minor is not None:
        payouts = [p for p in payouts if -tx_amount(p) == int(bank_amount_minor)]

    matches: list[PayoutMatch] = []
    for payout in payouts:
        payout_date = sweden_dt(str(payout["timestamp"])).date()
        distance = abs((payout_date - bank_date).days) if bank_date is not None else None
        matches.append(PayoutMatch(
            payout=payout,
            date_distance_days=distance,
            exact_date=(bank_date is not None and payout_date == bank_date),
            exact_amount=(bank_amount_minor is not None and -tx_amount(payout) == int(bank_amount_minor)),
        ))

    if bank_date is not None:
        exact = [m for m in matches if m.exact_date]
        if exact:
            matches = exact
        else:
            matches = [m for m in matches if m.date_distance_days is not None and m.date_distance_days <= nearby_days]

    return sorted(
        matches,
        key=lambda m: (
            m.date_distance_days if m.date_distance_days is not None else 0,
            -sweden_dt(str(m.payout["timestamp"])).timestamp(),
        ),
    )


def tx_type(tx: dict[str, Any]) -> str:
    return str(tx.get("originatorTransactionType", "UNKNOWN"))


def tx_amount(tx: dict[str, Any]) -> int:
    try:
        return int(tx.get("amount", 0))
    except Exception:
        return 0


def find_payouts(transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payouts = [t for t in transactions if tx_type(t) == "PAYOUT"]
    return sorted(payouts, key=lambda t: parse_dt(str(t["timestamp"])))


def segment_for_payout(
    transactions: list[dict[str, Any]], payout_uuid: str
) -> tuple[dict[str, Any], dict[str, Any] | None, list[dict[str, Any]]]:
    ordered = sorted(transactions, key=lambda t: (parse_dt(str(t["timestamp"])), str(t.get("originatingTransactionUuid", ""))))
    payout_indexes = [i for i, t in enumerate(ordered) if tx_type(t) == "PAYOUT"]
    selected_index = None
    for i in payout_indexes:
        if str(ordered[i].get("originatingTransactionUuid")) == payout_uuid:
            selected_index = i
            break
    if selected_index is None:
        raise ValueError("Selected payout was not found in the fetched Finance API history.")

    previous_payout_index = None
    for i in payout_indexes:
        if i < selected_index:
            previous_payout_index = i
        else:
            break

    start_index = previous_payout_index + 1 if previous_payout_index is not None else 0
    segment = ordered[start_index : selected_index + 1]
    previous = ordered[previous_payout_index] if previous_payout_index is not None else None
    return ordered[selected_index], previous, segment


def index_purchases_by_payment(purchases: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for purchase in purchases:
        for payment in purchase.get("payments") or []:
            uuid = payment.get("uuid")
            if uuid:
                index[str(uuid)] = purchase
    return index


def category_index(
    products: list[dict[str, Any]],
    categories: list[dict[str, Any]] | None = None,
) -> dict[str, str]:
    category_names = {
        str(category.get("uuid")): str(category.get("name") or "Ingen kategori")
        for category in (categories or [])
        if category.get("uuid")
    }
    result: dict[str, str] = {}
    for product in products:
        uuid = product.get("uuid")
        if not uuid:
            continue

        name = "Ingen kategori"
        category = product.get("category")
        if isinstance(category, dict):
            name = str(category.get("name") or category_names.get(str(category.get("uuid"))) or "Ingen kategori")
        elif isinstance(product.get("categories"), list) and product["categories"]:
            first = product["categories"][0]
            if isinstance(first, dict):
                name = str(first.get("name") or category_names.get(str(first.get("uuid"))) or "Ingen kategori")
            else:
                name = category_names.get(str(first), str(first) if first else "Ingen kategori")
        result[str(uuid)] = name
    return result


def _row_gross_minor(row: dict[str, Any]) -> int:
    if row.get("grossValue") is not None:
        return int(row["grossValue"])
    taxable = row.get("rowTaxableAmount")
    vat_pct = row.get("vatPercentage")
    if taxable is not None and vat_pct is not None:
        base = Decimal(str(taxable))
        rate = Decimal(str(vat_pct))
        return rounded_minor(base * (Decimal(1) + rate / Decimal(100)))
    qty = decimal_qty(row.get("quantity", 0))
    unit = Decimal(str(row.get("unitPrice", 0)))
    return rounded_minor(qty * unit)


def summarize(
    payout: dict[str, Any],
    previous_payout: dict[str, Any] | None,
    segment: list[dict[str, Any]],
    all_purchases: list[dict[str, Any]],
    product_library: list[dict[str, Any]] | None = None,
    category_library: list[dict[str, Any]] | None = None,
) -> PayoutPackage:
    finance_payment_uuids = {
        str(t.get("originatingTransactionUuid"))
        for t in segment
        if tx_type(t) == "PAYMENT" and t.get("originatingTransactionUuid")
    }
    purchase_index = index_purchases_by_payment(all_purchases)
    unmatched = {uuid for uuid in finance_payment_uuids if uuid not in purchase_index}

    included: dict[str, dict[str, Any]] = {}
    matched_payment_uuids: set[str] = set()
    split_tender: set[str] = set()
    for payment_uuid in sorted(finance_payment_uuids):
        purchase = purchase_index.get(payment_uuid)
        if not purchase:
            continue
        puid = str(purchase.get("purchaseUUID1") or purchase.get("purchaseUUID") or id(purchase))
        included[puid] = purchase
        matched_payment_uuids.add(payment_uuid)

    for puid, purchase in included.items():
        all_payment_uuids = {
            str(p.get("uuid"))
            for p in purchase.get("payments") or []
            if p.get("uuid")
        }
        included_payment_sum = sum(
            int(p.get("amount", 0))
            for p in purchase.get("payments") or []
            if str(p.get("uuid")) in finance_payment_uuids
        )
        purchase_amount = int(purchase.get("amount", 0))
        if all_payment_uuids - finance_payment_uuids or included_payment_sum != purchase_amount:
            split_tender.add(puid)

    selected_purchases = list(included.values())
    payment_total = sum(tx_amount(t) for t in segment if tx_type(t) == "PAYMENT")
    fee_total = sum(tx_amount(t) for t in segment if tx_type(t) == "PAYMENT_FEE")
    payout_minor = tx_amount(payout)
    other_by_type: dict[str, int] = {}
    for t in segment:
        kind = tx_type(t)
        if kind in {"PAYMENT", "PAYMENT_FEE", "PAYOUT"}:
            continue
        other_by_type[kind] = other_by_type.get(kind, 0) + tx_amount(t)
    other_total = sum(other_by_type.values())
    ledger_difference = payment_total + fee_total + other_total + payout_minor
    purchase_total = sum(int(p.get("amount", 0)) for p in selected_purchases)
    purchase_vs_payment = purchase_total - payment_total

    cat_index = category_index(product_library or [], category_library or [])
    vat_map: dict[Decimal, VatRow] = {}
    product_map: dict[tuple[str, str, str], ProductRow] = {}
    category_map: dict[str, CategoryRow] = {}
    payment_map: dict[str, PaymentRow] = {}
    daily_sales: dict[str, int] = {}

    for purchase in selected_purchases:
        pdate = sweden_dt(str(purchase["timestamp"])).date().isoformat()
        daily_sales[pdate] = daily_sales.get(pdate, 0) + int(purchase.get("amount", 0))

        grouped = purchase.get("groupedVatAmounts") or {}
        net_by_rate: dict[Decimal, int] = {}
        for row in purchase.get("products") or []:
            rate = Decimal(str(row.get("vatPercentage", 0)))
            net_by_rate[rate] = net_by_rate.get(rate, 0) + int(row.get("rowTaxableAmount", 0) or 0)

            name = str(row.get("name") or "Öppet belopp")
            variant = str(row.get("variantName") or "")
            category = cat_index.get(str(row.get("productUuid")), "Ingen kategori")
            key = (name, variant, category)
            item = product_map.setdefault(key, ProductRow(name=name, variant=variant, category=category))
            qty = decimal_qty(row.get("quantity", 0))
            if qty < 0:
                item.returns += abs(qty)
            else:
                item.quantity += qty
            row_gross_minor = _row_gross_minor(row)
            item.gross_minor += row_gross_minor

            category_item = category_map.setdefault(category, CategoryRow(category=category))
            if qty < 0:
                category_item.returns += abs(qty)
            else:
                category_item.quantity += qty
            category_item.gross_minor += row_gross_minor

        for rate_text, gross in grouped.items():
            rate = Decimal(str(rate_text))
            gross_minor = int(gross)
            net_minor = net_by_rate.get(rate)
            if net_minor is None:
                if rate == 0:
                    net_minor = gross_minor
                else:
                    net_minor = rounded_minor(Decimal(gross_minor) / (Decimal(1) + rate / Decimal(100)))
            row = vat_map.setdefault(rate, VatRow(rate=rate))
            row.gross_minor += gross_minor
            row.net_minor += net_minor
            row.vat_minor += gross_minor - net_minor

        for payment in purchase.get("payments") or []:
            puuid = str(payment.get("uuid", ""))
            if puuid not in finance_payment_uuids:
                continue
            ptype = str(payment.get("type") or "UNKNOWN")
            prow = payment_map.setdefault(ptype, PaymentRow(payment_type=ptype))
            prow.amount_minor += int(payment.get("amount", 0))

    return PayoutPackage(
        payout=payout,
        previous_payout=previous_payout,
        finance_transactions=segment,
        purchases=selected_purchases,
        matched_payment_uuids=matched_payment_uuids,
        unmatched_payment_uuids=unmatched,
        split_tender_purchase_uuids=split_tender,
        payment_total_minor=payment_total,
        fee_total_minor=fee_total,
        other_finance_total_minor=other_total,
        payout_minor=payout_minor,
        ledger_difference_minor=ledger_difference,
        purchase_total_minor=purchase_total,
        purchase_vs_payment_difference_minor=purchase_vs_payment,
        vat_rows=sorted(vat_map.values(), key=lambda r: r.rate, reverse=True),
        product_rows=sorted(product_map.values(), key=lambda r: r.gross_minor, reverse=True),
        category_rows=sorted(category_map.values(), key=lambda r: (r.quantity, r.gross_minor), reverse=True),
        payment_rows=sorted(payment_map.values(), key=lambda r: r.amount_minor, reverse=True),
        daily_sales=dict(sorted(daily_sales.items())),
        other_finance_by_type=dict(sorted(other_by_type.items())),
    )

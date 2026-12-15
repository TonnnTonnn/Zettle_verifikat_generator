from __future__ import annotations

from io import StringIO, BytesIO
from pathlib import Path
import csv
import json
import zipfile
from typing import Any

from .accounting import JournalLine
from .reconcile import PayoutPackage
from .utils import json_bytes, sha256_bytes


def _csv_bytes(rows: list[list[Any]]) -> bytes:
    output = StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")


def build_package_zip(
    package: PayoutPackage,
    pdf_bytes: bytes,
    journal: list[JournalLine],
    *,
    metadata: dict[str, Any],
) -> bytes:
    files: dict[str, bytes] = {}
    files["bokforingsunderlag.pdf"] = pdf_bytes
    files["raw/finance_transactions.json"] = json_bytes(package.finance_transactions)
    files["raw/purchases.json"] = json_bytes(package.purchases)
    files["metadata.json"] = json_bytes(metadata)

    files["csv/moms.csv"] = _csv_bytes(
        [["momssats", "exkl_moms_minor", "moms_minor", "inkl_moms_minor"]]
        + [[str(v.rate), v.net_minor, v.vat_minor, v.gross_minor] for v in package.vat_rows]
    )
    files["csv/produkter.csv"] = _csv_bytes(
        [["produkt", "variant", "kategori", "salt", "returer", "belopp_minor"]]
        + [[p.name, p.variant, p.category, str(p.quantity), str(p.returns), p.gross_minor] for p in package.product_rows]
    )
    files["csv/kategorier.csv"] = _csv_bytes(
        [["kategori", "forsaljningar", "returer", "belopp_minor"]]
        + [[c.category, str(c.quantity), str(c.returns), c.gross_minor] for c in package.category_rows]
    )
    files["csv/kontering.csv"] = _csv_bytes(
        [["konto", "text", "debet_minor", "kredit_minor"]]
        + [[j.account, j.description, j.debit_minor, j.credit_minor] for j in journal]
    )
    files["csv/dagssummor.csv"] = _csv_bytes(
        [["datum", "belopp_minor"]] + [[d, a] for d, a in package.daily_sales.items()]
    )
    files["csv/finance_transaktioner.csv"] = _csv_bytes(
        [["timestamp", "typ", "uuid", "belopp_minor"]]
        + [[
            t.get("timestamp", ""),
            t.get("originatorTransactionType", ""),
            t.get("originatingTransactionUuid", ""),
            t.get("amount", 0),
        ] for t in package.finance_transactions]
    )

    manifest = {
        "files": {
            name: {"sha256": sha256_bytes(data), "bytes": len(data)}
            for name, data in sorted(files.items())
        }
    }
    files["manifest.json"] = json_bytes(manifest)

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buffer.getvalue()

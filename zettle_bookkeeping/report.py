from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

from .accounting import JournalLine
from .reconcile import PayoutPackage
from .utils import SWEDEN_TZ, format_sek, parse_dt, sweden_dt


def _qty(q: Decimal) -> str:
    if q == q.to_integral():
        return str(int(q))
    return format(q.normalize(), "f")


def _table(data: list[list[Any]], widths=None, right_cols: set[int] | None = None) -> Table:
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8E8E8")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#BDBDBD")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for col in right_cols or set():
        style.append(("ALIGN", (col, 1), (col, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def build_pdf(
    package: PayoutPackage,
    journal: list[JournalLine],
    *,
    organization_name: str = "",
    organization_number: str = "",
    verification_number: str = "",
    bank_date: str = "",
    bank_amount_minor: int | None = None,
    bank_match_note: str = "",
) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title="Bokföringsunderlag Zettle utbetalning",
        author="Zettle Bookkeeping Export",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8.5, leading=11))
    styles.add(ParagraphStyle(name="Money", parent=styles["BodyText"], alignment=TA_RIGHT, fontSize=9))
    story = []

    story.append(Paragraph("Bokföringsunderlag - Zettle utbetalning", styles["Title"]))
    status = "AVSTÄMD" if package.exact else "KONTROLL KRÄVS"
    story.append(Paragraph(f"Status: <b>{status}</b>", styles["Heading2"]))

    meta = []
    if organization_name:
        meta.append(["Organisation", organization_name])
    if organization_number:
        meta.append(["Organisationsnummer", organization_number])
    if verification_number:
        meta.append(["Verifikationsnummer", verification_number])
    days = list(package.daily_sales)
    if not days:
        sales_period = "Inga matchade försäljningsdagar"
    elif len(days) == 1:
        sales_period = days[0]
    else:
        sales_period = f"{days[0]} till {days[-1]}"

    if bank_date:
        meta.append(["Bankdatum angivet av användaren", bank_date])
    if bank_amount_minor is not None:
        meta.append(["Bankbelopp angivet av användaren", format_sek(bank_amount_minor)])
    meta.extend([
        ["Zettle utbetalningsdatum", sweden_dt(str(package.payout["timestamp"])).strftime("%Y-%m-%d %H:%M")],
        ["Försäljningsdagar som ingår", sales_period],
        ["Zettle payout UUID", str(package.payout.get("originatingTransactionUuid", ""))],
        ["Utbetalt", format_sek(-package.payout_minor)],
    ])
    story.append(_table([["Fält", "Värde"]] + meta, widths=[55 * mm, 115 * mm]))
    if bank_match_note:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(f"Bankmatchning: {bank_match_note}", styles["Small"]))
    story.append(Spacer(1, 6 * mm))

    reconciliation = [
        ["Post", "Belopp"],
        ["Betalningar i Zettle liquid", format_sek(package.payment_total_minor)],
        ["Zettle avgifter", format_sek(package.fee_total_minor)],
        ["Övriga Zettle transaktioner", format_sek(package.other_finance_total_minor)],
        ["Payout från Zettle liquid", format_sek(package.payout_minor)],
        ["Avstämningsdifferens", format_sek(package.ledger_difference_minor)],
    ]
    story.append(Paragraph("Avstämning mot utbetalning", styles["Heading2"]))
    story.append(_table(reconciliation, widths=[120 * mm, 50 * mm], right_cols={1}))
    story.append(Spacer(1, 4 * mm))

    sales_check = [
        ["Kontroll", "Belopp"],
        ["Matchade köp enligt Purchase API", format_sek(package.purchase_total_minor)],
        ["Betalningar enligt Finance API", format_sek(package.payment_total_minor)],
        ["Skillnad", format_sek(package.purchase_vs_payment_difference_minor)],
    ]
    story.append(_table(sales_check, widths=[120 * mm, 50 * mm], right_cols={1}))

    if package.unmatched_payment_uuids:
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(
            f"<b>Kontroll krävs:</b> {len(package.unmatched_payment_uuids)} Finance betalningar kunde inte matchas mot Purchase API inom den hämtade köphistoriken.",
            styles["Small"],
        ))
    if package.split_tender_purchase_uuids:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(
            f"<b>Kontroll krävs:</b> {len(package.split_tender_purchase_uuids)} köp innehåller betalningar som inte helt motsvarar Finance betalningarna i denna payout. Produkt och momsallokering kan därför inte betraktas som exakt för utbetalningen.",
            styles["Small"],
        ))

    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Försäljning per dag", styles["Heading2"]))
    daily = [["Datum", "Belopp"]] + [[day, format_sek(amount)] for day, amount in package.daily_sales.items()]
    story.append(_table(daily, widths=[85 * mm, 85 * mm], right_cols={1}))

    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Försäljning per momssats", styles["Heading2"]))
    vat_data = [["Momssats", "Exkl. moms", "Moms", "Inkl. moms"]]
    for row in package.vat_rows:
        rate = format(row.rate.normalize(), "f")
        vat_data.append([f"{rate}%", format_sek(row.net_minor), format_sek(row.vat_minor), format_sek(row.gross_minor)])
    story.append(_table(vat_data, widths=[30 * mm, 47 * mm, 46 * mm, 47 * mm], right_cols={1, 2, 3}))

    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Betalningstyper", styles["Heading2"]))
    payment_data = [["Betalningstyp", "Belopp"]] + [
        [row.payment_type, format_sek(row.amount_minor)] for row in package.payment_rows
    ]
    story.append(_table(payment_data, widths=[110 * mm, 60 * mm], right_cols={1}))

    if package.other_finance_by_type:
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph("Övriga Finance API transaktioner", styles["Heading2"]))
        other = [["Typ", "Belopp"]] + [[k, format_sek(v)] for k, v in package.other_finance_by_type.items()]
        story.append(_table(other, widths=[110 * mm, 60 * mm], right_cols={1}))

    story.append(PageBreak())
    story.append(Paragraph("Försäljning per kategori", styles["Heading2"]))
    category_data = [["Kategori", "Försäljningar", "Returer", "Totalbelopp"]]
    for row in package.category_rows:
        category_data.append([
            row.category,
            _qty(row.quantity),
            _qty(row.returns),
            format_sek(row.gross_minor),
        ])
    category_data.append([
        "Totalbelopp",
        "",
        "",
        format_sek(sum(row.gross_minor for row in package.category_rows)),
    ])
    story.append(_table(category_data, widths=[74 * mm, 32 * mm, 30 * mm, 36 * mm], right_cols={1, 2, 3}))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(
        "Kategorier hämtas från den aktuella Product Library posten. Om en produktkategori har ändrats efter försäljningen kan kategorin skilja sig från den historiska kategorin vid köptillfället.",
        styles["Small"],
    ))

    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Försäljning per produkt", styles["Heading2"]))
    product_data = [["Produkt", "Variant", "Kategori", "Sålt", "Returer", "Belopp"]]
    for row in package.product_rows:
        product_data.append([
            row.name,
            row.variant,
            row.category,
            _qty(row.quantity),
            _qty(row.returns),
            format_sek(row.gross_minor),
        ])
    story.append(_table(product_data, widths=[43 * mm, 31 * mm, 34 * mm, 18 * mm, 18 * mm, 28 * mm], right_cols={3, 4, 5}))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Kategori hämtas från den aktuella Product Library posten. Purchase API lagrar inte en separat historisk kategorietikett i köpobjektet, så en senare kategoriändring kan påverka denna kolumn.",
        styles["Small"],
    ))

    story.append(PageBreak())
    story.append(Paragraph("Konteringsförslag", styles["Heading2"]))
    journal_data = [["Konto", "Text", "Debet", "Kredit"]]
    for line in journal:
        journal_data.append([
            line.account,
            line.description,
            format_sek(line.debit_minor) if line.debit_minor else "",
            format_sek(line.credit_minor) if line.credit_minor else "",
        ])
    story.append(_table(journal_data, widths=[24 * mm, 80 * mm, 33 * mm, 33 * mm], right_cols={2, 3}))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Konton i konteringsförslaget kommer från användarens egen kontomappning. Programmet väljer inte BAS konton automatiskt. Underlaget bör inte bokföras automatiskt när status är KONTROLL KRÄVS.",
        styles["Small"],
    ))

    story.append(PageBreak())
    story.append(Paragraph("Underliggande köp", styles["Heading2"]))
    purchase_data = [["Tid", "Kvittonr", "Purchase UUID", "Belopp"]]
    for purchase in sorted(package.purchases, key=lambda p: parse_dt(str(p["timestamp"]))):
        purchase_data.append([
            sweden_dt(str(purchase["timestamp"])).strftime("%Y-%m-%d %H:%M:%S"),
            str(purchase.get("globalPurchaseNumber") or purchase.get("purchaseNumber") or ""),
            str(purchase.get("purchaseUUID1") or purchase.get("purchaseUUID") or ""),
            format_sek(int(purchase.get("amount", 0))),
        ])
    story.append(_table(purchase_data, widths=[38 * mm, 25 * mm, 78 * mm, 29 * mm], right_cols={3}))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(
        f"Rapport skapad {datetime.now(SWEDEN_TZ).strftime('%Y-%m-%d %H:%M:%S %Z')} från Zettle Finance API, Purchase API och, när behörighet finns, Product Library API.",
        styles["Small"],
    ))

    doc.build(story)
    return buffer.getvalue()

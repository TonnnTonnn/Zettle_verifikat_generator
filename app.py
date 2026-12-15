from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st

from zettle_bookkeeping.api import ZettleClient, ZettleApiError
from zettle_bookkeeping.reconcile import (
    find_payout_matches,
    segment_for_payout,
    summarize,
    tx_type,
)
from zettle_bookkeeping.accounting import make_journal
from zettle_bookkeeping.report import build_pdf
from zettle_bookkeeping.export import build_package_zip
from zettle_bookkeeping.utils import (
    SWEDEN_TZ,
    format_sek,
    parse_dt,
    parse_sek_input,
    safe_filename,
    sweden_dt,
)


APP_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = APP_DIR / "generated_reports"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Zettle bokföringsunderlag", layout="wide")
st.title("Zettle bokföringsunderlag")
st.caption(
    "Ange datum och eller belopp från bankkontot. Programmet hittar motsvarande Zettle payout, "
    "identifierar försäljningsdagarna och skapar ett färdigt bokföringsunderlag."
)

with st.sidebar:
    st.header("Zettle åtkomst")
    client_id = st.text_input("Client ID")
    api_key = st.text_input("API key", type="password")
    st.caption("Client ID och API key används bara i den körande processen och skrivs inte till rapportfilerna.")

    st.header("Organisation")
    organization_name = st.text_input("Organisationsnamn")
    organization_number = st.text_input("Organisationsnummer")
    verification_number = st.text_input("Verifikationsnummer", placeholder="Valfritt")

    st.header("Kontomappning")
    st.caption("Lämna tomt om du bara vill ha belopp och texter. Programmet väljer inte BAS konton åt dig.")
    bank_account = st.text_input("Bankkonto i bokföringen")
    fee_account = st.text_input("Konto för Zettle avgifter")
    adjustment_account = st.text_input("Konto för övriga Zettle justeringar")
    sales_25 = st.text_input("Försäljningskonto 25%")
    vat_25 = st.text_input("Utgående momskonto 25%")
    sales_12 = st.text_input("Försäljningskonto 12%")
    vat_12 = st.text_input("Utgående momskonto 12%")
    sales_6 = st.text_input("Försäljningskonto 6%")
    vat_6 = st.text_input("Utgående momskonto 6%")
    sales_0 = st.text_input("Försäljningskonto 0%")

accounts = {
    "bank_account": bank_account,
    "fee_account": fee_account,
    "adjustment_account": adjustment_account,
    "sales_accounts": {"25": sales_25, "12": sales_12, "6": sales_6, "0": sales_0},
    "vat_accounts": {"25": vat_25, "12": vat_12, "6": vat_6},
}


def _finance_search_window(bank_date, use_date: bool) -> tuple[datetime, datetime]:
    if use_date:
        local_end = datetime.combine(bank_date + timedelta(days=4), datetime.min.time(), tzinfo=SWEDEN_TZ)
    else:
        local_end = datetime.combine(datetime.now(SWEDEN_TZ).date() + timedelta(days=1), datetime.min.time(), tzinfo=SWEDEN_TZ)
    local_start = local_end - timedelta(days=1120)
    return local_start.astimezone(timezone.utc), local_end.astimezone(timezone.utc)


def _match_note(payout: dict, bank_date, bank_amount_minor: int | None) -> str:
    parts = []
    payout_date = sweden_dt(str(payout["timestamp"])).date()
    if bank_amount_minor is not None:
        parts.append("Beloppet matchar Zettle payout exakt till öret.")
    if bank_date is not None:
        if payout_date == bank_date:
            parts.append("Zettle payout datum matchar angivet bankdatum.")
        else:
            days = abs((payout_date - bank_date).days)
            parts.append(f"Zettle payout datum ligger {days} kalenderdagar från angivet bankdatum.")
    return " ".join(parts)


def _generate(selected_uuid: str, finance_history: list[dict], client: ZettleClient, bank_date, bank_amount_minor: int | None):
    payout, previous, segment = segment_for_payout(finance_history, selected_uuid)
    if previous is None:
        raise RuntimeError(
            "Ingen tidigare payout hittades i den hämtade Finance API historiken. "
            "Underlaget stoppas eftersom payout intervallet inte kan avgränsas säkert."
        )

    payout_time = parse_dt(str(payout["timestamp"]))

    # Finance timestamps can occur some hours after the actual card purchase.
    # Fetch only the purchase window needed for this payout instead of requesting
    # three years of purchase history. The API client also clamps the lower bound
    # to Zettle's rolling three-year Purchase API retention limit.
    payment_times = [
        parse_dt(str(tx["timestamp"]))
        for tx in segment
        if tx_type(tx) == "PAYMENT" and tx.get("timestamp")
    ]
    if payment_times:
        purchase_start = min(payment_times) - timedelta(days=2)
    else:
        purchase_start = parse_dt(str(previous["timestamp"])) - timedelta(days=2)
    purchase_end = payout_time + timedelta(days=1)

    with st.spinner("Hämtar Purchase API och matchar betalningar mot kvitton..."):
        purchases = client.purchases(purchase_start, purchase_end)

    products = []
    categories = []
    product_warning = None
    try:
        with st.spinner("Hämtar Product Library för kategorier..."):
            products = client.products()
            categories = client.categories()
    except ZettleApiError as exc:
        product_warning = str(exc)

    package = summarize(payout, previous, segment, purchases, products, categories)
    journal = make_journal(package, accounts)
    note = _match_note(payout, bank_date, bank_amount_minor)
    pdf = build_pdf(
        package,
        journal,
        organization_name=organization_name,
        organization_number=organization_number,
        verification_number=verification_number,
        bank_date=bank_date.isoformat() if bank_date is not None else "",
        bank_amount_minor=bank_amount_minor,
        bank_match_note=note,
    )
    metadata = {
        "organization_name": organization_name,
        "organization_number": organization_number,
        "verification_number": verification_number,
        "bank_date_entered": bank_date.isoformat() if bank_date is not None else None,
        "bank_amount_minor_entered": bank_amount_minor,
        "bank_match_note": note,
        "payout_uuid": selected_uuid,
        "payout_timestamp": payout.get("timestamp"),
        "exact": package.exact,
        "generated_at": datetime.now(SWEDEN_TZ).isoformat(),
        "product_library_warning": product_warning,
    }
    zip_bytes = build_package_zip(package, pdf, journal, metadata=metadata)

    payout_date = sweden_dt(str(package.payout["timestamp"])).date().isoformat()
    amount_part = str(-package.payout_minor)
    base = safe_filename(
        f"zettle_{payout_date}_{amount_part}_{package.payout.get('originatingTransactionUuid', '')}"
    )
    pdf_path = OUTPUT_DIR / f"{base}.pdf"
    zip_path = OUTPUT_DIR / f"{base}.zip"
    pdf_path.write_bytes(pdf)
    zip_path.write_bytes(zip_bytes)

    st.session_state.generated = (
        package,
        pdf,
        zip_bytes,
        product_warning,
        bank_date,
        bank_amount_minor,
        note,
        str(pdf_path),
        str(zip_path),
    )


st.subheader("1. Hitta bankutbetalningen")
col1, col2 = st.columns(2)
with col1:
    use_date = st.checkbox("Sök med datum", value=True)
    bank_date = st.date_input(
        "Datum på bankkontot",
        value=datetime.now(SWEDEN_TZ).date(),
        disabled=not use_date,
    )
with col2:
    amount_text = st.text_input(
        "Belopp på bankkontot",
        placeholder="Till exempel 14 862,80",
        help="Valfritt om du söker med datum. Beloppet matchas exakt till öret.",
    )

st.caption(
    "Du kan ange bara datum, bara belopp eller båda. Vid datumsökning används först exakt datum. "
    "Om ingen payout finns den dagen visas endast payout inom tre kalenderdagar. Programmet väljer aldrig automatiskt mellan flera träffar."
)
st.info(
    "När en payout har identifierats skapas PDF-filen direkt. Den visas längst ned på sidan med en tydlig nedladdningsknapp "
    "och sparas samtidigt i mappen generated_reports bredvid app.py."
)

if st.button("Hitta payout och skapa färdig PDF", type="primary"):
    st.session_state.pop("generated", None)
    st.session_state.pop("pending_matches", None)

    if not client_id or not api_key:
        st.error("Fyll i Client ID och API key.")
    else:
        try:
            bank_amount_minor = parse_sek_input(amount_text) if amount_text.strip() else None
            search_date = bank_date if use_date else None
            if search_date is None and bank_amount_minor is None:
                raise ValueError("Ange datum, belopp eller båda.")

            client = ZettleClient(client_id, api_key)
            client.authenticate()
            start, end = _finance_search_window(bank_date, use_date)
            with st.spinner("Söker efter motsvarande Zettle payout i Finance API..."):
                finance_history = client.finance_transactions(start, end)

            matches = find_payout_matches(
                finance_history,
                bank_date=search_date,
                bank_amount_minor=bank_amount_minor,
                nearby_days=3,
            )
            if not matches:
                criteria = []
                if search_date is not None:
                    criteria.append(f"datum {search_date.isoformat()}")
                if bank_amount_minor is not None:
                    criteria.append(f"belopp {format_sek(bank_amount_minor)}")
                st.error("Ingen Zettle payout hittades för " + " och ".join(criteria) + ".")
            elif len(matches) == 1:
                st.session_state.client = client
                st.session_state.finance_history = finance_history
                _generate(matches[0].uuid, finance_history, client, search_date, bank_amount_minor)
            else:
                st.session_state.client = client
                st.session_state.finance_history = finance_history
                st.session_state.pending_matches = (matches, search_date, bank_amount_minor)
        except Exception as exc:
            st.exception(exc)

if "pending_matches" in st.session_state:
    matches, search_date, bank_amount_minor = st.session_state.pending_matches
    st.warning("Flera Zettle payouts matchar sökningen. Välj den som motsvarar banktransaktionen.")

    labels = {}
    for match in matches:
        payout = match.payout
        uuid = match.uuid
        local_dt = sweden_dt(str(payout["timestamp"]))
        distance = ""
        if match.date_distance_days is not None and not match.exact_date:
            distance = f"  {match.date_distance_days} dag(ar) från bankdatum"
        labels[uuid] = f"{local_dt.strftime('%Y-%m-%d %H:%M')}  {format_sek(-int(payout.get('amount', 0)))}{distance}  {uuid}"

    selected_uuid = st.selectbox("Matchande Zettle payouts", options=list(labels), format_func=lambda key: labels[key])
    if st.button("Skapa underlag för vald payout"):
        try:
            _generate(
                selected_uuid,
                st.session_state.finance_history,
                st.session_state.client,
                search_date,
                bank_amount_minor,
            )
            st.session_state.pop("pending_matches", None)
            st.rerun()
        except Exception as exc:
            st.exception(exc)

if "generated" in st.session_state:
    (
        package,
        pdf,
        zip_bytes,
        product_warning,
        bank_date_used,
        bank_amount_minor_used,
        note,
        pdf_path,
        zip_path,
    ) = st.session_state.generated
    st.divider()
    st.header("Klart - bokföringsunderlaget är skapat")

    if package.exact:
        st.success("Underlaget är avstämt mellan Finance API och de matchade Purchase API kvittona.")
    else:
        st.error("Kontroll krävs. En avstämningsskillnad, omatchad betalning eller split tender betalning har hittats.")

    if note:
        st.info(note)

    days = list(package.daily_sales)
    if not days:
        sales_period = "Inga matchade försäljningsdagar"
    elif len(days) == 1:
        sales_period = days[0]
    else:
        sales_period = f"{days[0]} till {days[-1]}"

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Utbetalning", format_sek(-package.payout_minor))
    m2.metric("Försäljningsdagar", sales_period)
    m3.metric("Zettle avgifter", format_sek(package.fee_total_minor))
    m4.metric("Avstämningsdifferens", format_sek(package.ledger_difference_minor))

    if product_warning:
        st.warning("Produktkategorier kunde inte hämtas. READ:PRODUCT kan saknas. Finance och Purchase avstämningen påverkas inte.")

    payout_date = sweden_dt(str(package.payout["timestamp"])).date().isoformat()
    amount_part = str(-package.payout_minor)
    base = safe_filename(f"zettle_{payout_date}_{amount_part}_{package.payout.get('originatingTransactionUuid', '')}")

    st.success("PDF och ZIP har också sparats automatiskt på datorn där programmet körs.")
    st.code(f"PDF: {pdf_path}\nZIP: {zip_path}")

    d1, d2 = st.columns(2)
    with d1:
        st.download_button(
            "Ladda ned färdigt PDF underlag",
            data=pdf,
            file_name=f"{base}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    with d2:
        st.download_button(
            "Ladda ned komplett ZIP underlag",
            data=zip_bytes,
            file_name=f"{base}.zip",
            mime="application/zip",
            use_container_width=True,
        )

    st.subheader("Försäljning per dag")
    st.dataframe([
        {"Datum": day, "Belopp": format_sek(amount)}
        for day, amount in package.daily_sales.items()
    ], use_container_width=True)

    st.subheader("Försäljning per kategori")
    st.dataframe([
        {
            "Kategori": c.category,
            "Försäljningar": str(c.quantity),
            "Returer": str(c.returns),
            "Totalbelopp": format_sek(c.gross_minor),
        }
        for c in package.category_rows
    ], use_container_width=True)

    st.subheader("Moms")
    st.dataframe([
        {
            "Momssats": f"{v.rate}%",
            "Exkl moms": format_sek(v.net_minor),
            "Moms": format_sek(v.vat_minor),
            "Inkl moms": format_sek(v.gross_minor),
        }
        for v in package.vat_rows
    ], use_container_width=True)

    st.subheader("Konteringsförslag")
    st.dataframe([
        {
            "Konto": j.account,
            "Text": j.description,
            "Debet": format_sek(j.debit_minor) if j.debit_minor else "",
            "Kredit": format_sek(j.credit_minor) if j.credit_minor else "",
        }
        for j in make_journal(package, accounts)
    ], use_container_width=True)

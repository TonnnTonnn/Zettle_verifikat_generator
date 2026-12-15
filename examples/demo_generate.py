from __future__ import annotations

from pathlib import Path

from zettle_bookkeeping.reconcile import summarize
from zettle_bookkeeping.accounting import make_journal
from zettle_bookkeeping.report import build_pdf
from zettle_bookkeeping.export import build_package_zip


finance = [
    {
        "timestamp": "2026-05-07T09:00:00+00:00",
        "amount": -100000,
        "originatorTransactionType": "PAYOUT",
        "originatingTransactionUuid": "00000000-0000-0000-0000-000000000001",
    },
    {
        "timestamp": "2026-05-08T19:00:00+00:00",
        "amount": 708000,
        "originatorTransactionType": "PAYMENT",
        "originatingTransactionUuid": "10000000-0000-0000-0000-000000000001",
    },
    {
        "timestamp": "2026-05-08T19:00:00+00:00",
        "amount": -10650,
        "originatorTransactionType": "PAYMENT_FEE",
        "originatingTransactionUuid": "10000000-0000-0000-0000-000000000001",
    },
    {
        "timestamp": "2026-05-09T19:00:00+00:00",
        "amount": 432500,
        "originatorTransactionType": "PAYMENT",
        "originatingTransactionUuid": "10000000-0000-0000-0000-000000000002",
    },
    {
        "timestamp": "2026-05-09T19:00:00+00:00",
        "amount": -6500,
        "originatorTransactionType": "PAYMENT_FEE",
        "originatingTransactionUuid": "10000000-0000-0000-0000-000000000002",
    },
    {
        "timestamp": "2026-05-10T19:00:00+00:00",
        "amount": 368500,
        "originatorTransactionType": "PAYMENT",
        "originatingTransactionUuid": "10000000-0000-0000-0000-000000000003",
    },
    {
        "timestamp": "2026-05-10T19:00:00+00:00",
        "amount": -5570,
        "originatorTransactionType": "PAYMENT_FEE",
        "originatingTransactionUuid": "10000000-0000-0000-0000-000000000003",
    },
    {
        "timestamp": "2026-05-11T09:00:00+00:00",
        "amount": -1486280,
        "originatorTransactionType": "PAYOUT",
        "originatingTransactionUuid": "00000000-0000-0000-0000-000000000002",
    },
]

category_demo = [
    ("öl", 243, 702500, 0),
    ("sprit", 79, 265500, 1),
    ("Ingen kategori", 61, 213500, 2),
    ("cider", 50, 130500, 1),
    ("Alkoläsk", 35, 106000, 2),
    ("öppen", 22, 46000, 2),
    ("alkfritt", 14, 18000, 1),
    ("mat", 3, 5500, 0),
    ("Vin", 2, 18500, 1),
    ("märke", 1, 3000, 2),
]

categories = []
products = []
purchase_products = [[], [], []]
for i, (category_name, quantity, gross_minor, day_index) in enumerate(category_demo, start=1):
    product_uuid = f"30000000-0000-0000-0000-{i:012d}"
    category_uuid = f"40000000-0000-0000-0000-{i:012d}"
    if category_name != "Ingen kategori":
        categories.append({"uuid": category_uuid, "name": category_name})
        product_categories = [category_uuid]
    else:
        product_categories = []
    products.append(
        {
            "uuid": product_uuid,
            "name": f"Demo {category_name}",
            "categories": product_categories,
        }
    )
    purchase_products[day_index].append(
        {
            "quantity": str(quantity),
            "name": f"Demo {category_name}",
            "variantName": "",
            "productUuid": product_uuid,
            "vatPercentage": 0,
            "unitPrice": 0,
            "rowTaxableAmount": gross_minor,
            "grossValue": gross_minor,
        }
    )

purchase_amounts = [708000, 432500, 368500]
purchase_dates = ["2026-05-08T18:55:00+00:00", "2026-05-09T18:55:00+00:00", "2026-05-10T18:55:00+00:00"]
purchases = []
for i in range(3):
    purchases.append(
        {
            "source": "POS",
            "purchaseUUID1": f"20000000-0000-0000-0000-{i + 1:012d}",
            "timestamp": purchase_dates[i],
            "purchaseNumber": 373 + i,
            "globalPurchaseNumber": 373 + i,
            "amount": purchase_amounts[i],
            "vatAmount": 0,
            "currency": "SEK",
            "products": purchase_products[i],
            "payments": [
                {
                    "uuid": f"10000000-0000-0000-0000-{i + 1:012d}",
                    "amount": purchase_amounts[i],
                    "type": "IZETTLE_CARD",
                }
            ],
            "groupedVatAmounts": {"0.0": purchase_amounts[i]},
            "refund": False,
        }
    )

payout = finance[-1]
previous = finance[0]
segment = finance[1:]
package = summarize(payout, previous, segment, purchases, products, categories)
accounts = {
    "bank_account": "",
    "fee_account": "",
    "adjustment_account": "",
    "sales_accounts": {"0": ""},
    "vat_accounts": {},
}
journal = make_journal(package, accounts)
pdf = build_pdf(
    package,
    journal,
    organization_name="DEMO",
    organization_number="",
    verification_number="DEMO-1",
    bank_date="2026-05-11",
    bank_amount_minor=1486280,
    bank_match_note="Beloppet matchar Zettle payout exakt till öret. Zettle payout datum matchar angivet bankdatum.",
)
zip_bytes = build_package_zip(
    package,
    pdf,
    journal,
    metadata={
        "demo": True,
        "exact": package.exact,
        "bank_date_entered": "2026-05-11",
        "bank_amount_minor_entered": 1486280,
    },
)

out = Path(__file__).resolve().parents[1] / "demo_output"
out.mkdir(exist_ok=True)
(out / "demo_bokforingsunderlag.pdf").write_bytes(pdf)
(out / "demo_bokforingsunderlag.zip").write_bytes(zip_bytes)
print(out / "demo_bokforingsunderlag.pdf")
print(out / "demo_bokforingsunderlag.zip")

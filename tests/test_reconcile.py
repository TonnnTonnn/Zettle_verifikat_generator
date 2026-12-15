from zettle_bookkeeping.reconcile import summarize


def test_exact_reconciliation():
    payout = {"timestamp": "2026-05-08T09:00:00+00:00", "amount": -9800, "originatorTransactionType": "PAYOUT", "originatingTransactionUuid": "payout"}
    previous = {"timestamp": "2026-05-07T09:00:00+00:00", "amount": -1000, "originatorTransactionType": "PAYOUT", "originatingTransactionUuid": "prev"}
    segment = [
        {"timestamp": "2026-05-07T10:00:00+00:00", "amount": 10000, "originatorTransactionType": "PAYMENT", "originatingTransactionUuid": "pay1"},
        {"timestamp": "2026-05-07T10:00:00+00:00", "amount": -200, "originatorTransactionType": "PAYMENT_FEE", "originatingTransactionUuid": "pay1"},
        payout,
    ]
    purchases = [{
        "purchaseUUID1": "purchase1",
        "timestamp": "2026-05-07T09:59:00+00:00",
        "amount": 10000,
        "vatAmount": 2000,
        "products": [{"quantity": "1", "name": "Item", "productUuid": "product1", "vatPercentage": 25, "rowTaxableAmount": 8000, "grossValue": 10000}],
        "payments": [{"uuid": "pay1", "amount": 10000, "type": "IZETTLE_CARD"}],
        "groupedVatAmounts": {"25.0": 10000},
    }]
    products = [{"uuid": "product1", "name": "Item", "categories": ["category1"]}]
    categories = [{"uuid": "category1", "name": "sprit"}]
    package = summarize(payout, previous, segment, purchases, products, categories)
    assert package.exact
    assert package.ledger_difference_minor == 0
    assert package.purchase_vs_payment_difference_minor == 0
    assert package.vat_rows[0].net_minor == 8000
    assert package.vat_rows[0].vat_minor == 2000
    assert len(package.category_rows) == 1
    assert package.category_rows[0].category == "sprit"
    assert package.category_rows[0].quantity == 1
    assert package.category_rows[0].gross_minor == 10000

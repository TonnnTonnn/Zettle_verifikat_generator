from datetime import date

from zettle_bookkeeping.reconcile import find_payout_matches
from zettle_bookkeeping.utils import parse_sek_input


TRANSACTIONS = [
    {
        "timestamp": "2026-05-11T09:00:00+00:00",
        "amount": -1486280,
        "originatorTransactionType": "PAYOUT",
        "originatingTransactionUuid": "p1",
    },
    {
        "timestamp": "2026-06-15T09:00:00+00:00",
        "amount": -1486280,
        "originatorTransactionType": "PAYOUT",
        "originatingTransactionUuid": "p2",
    },
    {
        "timestamp": "2026-05-12T09:00:00+00:00",
        "amount": -900000,
        "originatorTransactionType": "PAYOUT",
        "originatingTransactionUuid": "p3",
    },
]


def test_parse_sek_input():
    assert parse_sek_input("14 862,80") == 1486280
    assert parse_sek_input("14.862,80 kr") == 1486280
    assert parse_sek_input("14,862.80 SEK") == 1486280
    assert parse_sek_input("-14862.80") == 1486280


def test_find_by_exact_date_and_amount():
    matches = find_payout_matches(
        TRANSACTIONS,
        bank_date=date(2026, 5, 11),
        bank_amount_minor=1486280,
    )
    assert [m.uuid for m in matches] == ["p1"]
    assert matches[0].exact_date
    assert matches[0].exact_amount


def test_find_by_amount_only_returns_all_exact_amounts():
    matches = find_payout_matches(TRANSACTIONS, bank_amount_minor=1486280)
    assert {m.uuid for m in matches} == {"p1", "p2"}


def test_date_falls_back_to_nearby_without_guessing():
    matches = find_payout_matches(TRANSACTIONS, bank_date=date(2026, 5, 10), nearby_days=3)
    assert [m.uuid for m in matches] == ["p1", "p3"]
    assert matches[0].date_distance_days == 1
    assert matches[1].date_distance_days == 2


def test_amount_filters_before_nearby_date():
    matches = find_payout_matches(
        TRANSACTIONS,
        bank_date=date(2026, 5, 10),
        bank_amount_minor=1486280,
        nearby_days=3,
    )
    assert [m.uuid for m in matches] == ["p1"]

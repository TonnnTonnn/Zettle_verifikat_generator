from datetime import datetime, timezone

from zettle_bookkeeping.api import ZettleClient


class FakeClient(ZettleClient):
    def __init__(self, payload):
        super().__init__("client", "key")
        self.payload = payload

    def _get(self, url, *, params=None, context="Zettle API request"):
        return self.payload


def _range():
    start = datetime(2026, 5, 7, tzinfo=timezone.utc)
    end = datetime(2026, 8, 25, tzinfo=timezone.utc)
    return start, end


def test_finance_transactions_accepts_top_level_array():
    payload = [
        {
            "timestamp": "2026-05-11T09:00:00+00:00",
            "amount": -1486280,
            "originatorTransactionType": "PAYOUT",
            "originatingTransactionUuid": "p1",
        }
    ]
    start, end = _range()
    rows = FakeClient(payload).finance_transactions(start, end)
    assert rows == payload


def test_finance_transactions_accepts_wrapped_data_array():
    row = {
        "timestamp": "2026-05-11T09:00:00+00:00",
        "amount": -1486280,
        "originatorTransactionType": "PAYOUT",
        "originatingTransactionUuid": "p1",
    }
    start, end = _range()
    rows = FakeClient({"data": [row]}).finance_transactions(start, end)
    assert rows == [row]

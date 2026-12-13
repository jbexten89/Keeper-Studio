import tempfile
import unittest
from pathlib import Path

from keeperstudio import reports as R


class PaySlips(unittest.TestCase):
    def test_venmo_link_fills_amount_and_note(self):
        self.assertEqual(R.venmo_link("@James-Bexten", 1500, "Envelope 48 - Aislinn McGee"),
                         "https://venmo.com/u/James-Bexten?txn=pay&amount=15.00&note=Envelope%2048%20-%20Aislinn%20McGee")

    def test_pdf_pages(self):
        with tempfile.TemporaryDirectory() as t:
            slips = [{"name": f"Kid {i}", "env": f"Envelope {i}", "sub": "JV", "due_cents": 500, "total_cents": 500,
                      "paid_cents": 0, "memo": f"Envelope {i} - Kid {i}"} for i in range(5)]
            p = R.payment_slips_pdf({"name": "Test"}, slips, {"venmo": "James-Bexten", "note": "Thanks"}, Path(t) / "s.pdf")
            data = p.read_bytes()
            self.assertEqual(data.count(b"/Type /Page\n") + data.count(b"/Type /Page "), 2)


if __name__ == "__main__":
    unittest.main()

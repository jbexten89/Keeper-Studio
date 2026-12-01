import tempfile
import unittest
from pathlib import Path

from keeperstudio.orderbook import OrderBook


class SameKidTest(unittest.TestCase):
    """Two envelopes for the same kid (another parent, a grandparent) can be marked so."""

    def test_mark_and_unmark(self):
        with tempfile.TemporaryDirectory() as d:
            book = OrderBook(Path(d) / "a.sqlite3")
            try:
                sid = book.save_shoot({"name": "Winter Sports"})["id"]
                a = book.save_order(sid, {"envelope": "12", "image": "IMG_4398", "lines": [{"product_id": "pkg-b", "qty": 1}]})
                b = book.save_order(sid, {"envelope": "31", "image": "IMG_4398", "lines": [{"product_id": "pkg-g", "qty": 1}], "same_kid": True})
                self.assertEqual((a["same_kid"], b["same_kid"]), (0, 1))
                self.assertEqual(book.set_same_kid(sid, [a["id"], b["id"]], True), 2)
                self.assertTrue(all(o["same_kid"] for o in book.orders(sid)))
                book.set_same_kid(sid, [b["id"]], False)
                self.assertEqual({o["envelope"]: o["same_kid"] for o in book.orders(sid)}, {"12": 1, "31": 0})
            finally:
                book.close()


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from keeperstudio import order_routes as RT
from keeperstudio.orderbook import OrderBook


class ShootPricesTest(unittest.TestCase):
    """Changing the price list never re-prices envelopes already sold."""

    def test_old_shoots_keep_their_prices(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            prices = d / "prices.yaml"
            prices.write_text((Path(RT.__file__).resolve().parent.parent / "prices.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            book = OrderBook(d / "a.sqlite3")
            try:
                with mock.patch.object(RT, "book", book), mock.patch.object(RT, "prices_path", return_value=prices), \
                        mock.patch.object(RT, "_cat", None):
                    old = book.save_shoot({"name": "Fall Sports", "date": "2026-10-04"})["id"]  # made before shoots kept prices
                    self.assertEqual(RT.lock_unpriced_shoots(), 1)
                    book.save_order(old, {"athlete": "Kid", "team": "JV", "envelope": "1",
                                          "lines": [{"product_id": "misc-magnet-5x7", "qty": 1}], "paid_cents": 1000, "paid_method": "cash"})
                    self.assertEqual(RT.r_list({"shoot_id": old})["orders"][0]["summary"]["total_cents"], 1000)
                    # raise the 5x7 Magnet to $15
                    text = prices.read_text(encoding="utf-8")
                    import re
                    text2 = text.replace("label: 5x7 Magnet,     unit: 1, price: 10.00", "label: 5x7 Magnet,     unit: 1, price: 15.00")
                    self.assertNotEqual(text, text2)
                    prices.write_text(text2, encoding="utf-8")
                    RT._cat = None
                    o = RT.r_list({"shoot_id": old})["orders"][0]["summary"]
                    self.assertEqual((o["total_cents"], o["due_cents"]), (1000, 0))  # unchanged, still paid
                    self.assertFalse(RT.r_catalog({"shoot_id": old})["prices_current"])
                    new = RT.r_shoot_save({"shoot": {"name": "Winter Sports", "date": "2026-12-05"}})["shoot"]["id"]
                    self.assertEqual(RT.catalog(new).get("misc-magnet-5x7").price, 1500)
                    self.assertTrue(RT.r_catalog({"shoot_id": new})["prices_current"])
                    self.assertNotIn("prices", RT.r_shoots({})["shoots"][0])
                    RT.r_shoot_reprice({"shoot_id": old})
                    self.assertEqual(RT.r_list({"shoot_id": old})["orders"][0]["summary"]["due_cents"], 500)
            finally:
                book.close()


if __name__ == "__main__":
    unittest.main()

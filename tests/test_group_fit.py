import unittest
from types import SimpleNamespace as NS

from keeperstudio import engine


def cfg(*ratios):
    return NS(landscape_ratios=[NS(name=n, width=w, height=h) for n, w, h in ratios])


class GroupFit(unittest.TestCase):
    # a 4:3 photo like IMG_4651, with the team box drawn nearly edge to edge
    size = (4000, 3000)
    C = cfg(("10x8", 10, 8), ("7x5", 7, 5))

    def manual(self, width, top=150, height=2800):
        return {"kind": "group", "center_x": 2000, "top": top, "height": height}

    def test_wide_team_uses_full_height_and_flags_trim(self):
        # drawn box: 2800 high × 1.4 = 3920 wide — a 10x8 that holds it would be 3136 high
        f = engine.group_fit(self.manual(0), self.C, self.size)
        box, cut = f["10x8"]
        self.assertEqual(cut, "sides")
        self.assertEqual(box.height, 3000)            # reaches into ceiling and floor first
        self.assertEqual(box.width, 3750)
        self.assertLessEqual(box.left + box.width, 4000)
        box7, cut7 = f["7x5"]
        self.assertEqual(cut7, "")                    # 7x5 holds the whole team
        self.assertGreaterEqual(box7.width, 3920 - 2)

    def test_team_that_fits_is_not_flagged(self):
        f = engine.group_fit({"kind": "group", "center_x": 2000, "top": 800, "height": 1500}, self.C, self.size)
        self.assertTrue(all(c == "" for _, c in f.values()))


if __name__ == "__main__":
    unittest.main()


class OwnSize(unittest.TestCase):
    def test_size_drawn_on_its_own_is_exact(self):
        C = cfg(("10x8", 10, 8), ("7x5", 7, 5))
        m = {"kind": "group", "center_x": 2000, "top": 150, "height": 2800,
             "sizes": {"10x8": {"center_x": 1900, "top": 100, "height": 2800}}}
        f = engine.group_fit(m, C, (4000, 3000))
        box, cut = f["10x8"]
        self.assertEqual(cut, "")
        self.assertEqual((box.height, box.width), (2800, 3500))
        self.assertEqual(box.left, 1900 - 1750)
        self.assertEqual(box.top, 100)
        self.assertEqual(f["7x5"][1], "")   # 7x5 still from the team box

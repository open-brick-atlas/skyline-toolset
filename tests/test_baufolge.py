import unittest
from collections import Counter

from skyline.baufolge import verriegeln


class Folge(unittest.TestCase):
    def test_versetzt(self):
        unten = [("a", 0, 0, 1, 1), ("b", 1, 0, 2, 1), ("c", 3, 0, 1, 1)]
        oben = [("d", 0, 0, 2, 1), ("d", 2, 0, 2, 1)]
        schritte = verriegeln(unten, oben, 2)
        self.assertEqual([len(g) for g, _ in schritte], [2, 1])
        self.assertEqual(Counter(t for g, d in schritte for t in g + [d]), Counter(unten + oben))
        with self.assertRaises(ValueError):
            verriegeln(unten, oben, 1)

    def test_unmoeglich(self):
        a, b = ("e", 0, 0, 1, 1), ("e", 1, 0, 1, 1)
        for unten, oben in [([a, b], [a, b]), ([a, a], [a]), ([a], [a, b]), ([], [])]:
            with self.assertRaises(ValueError):
                verriegeln(unten, oben, 2)

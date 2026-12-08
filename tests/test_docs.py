import unittest

from fakes import C

D = C.docmod


class DocsTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.store = D.DocStore(tempfile.mkdtemp())

    def test_store_is_stable_and_counts_pages(self):
        a = self.store.store("x.pdf", ["uno", "due", "", ""])
        b = self.store.store("x.pdf", ["uno", "due"])
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(a["pages"], 2)

    def test_bad_id_is_refused(self):
        self.assertIsNone(self.store.load("../../etc/passwd"))

    def test_chunks_cover_all_pages_in_order(self):
        pages = ["x" * 1000] * 50
        parts = D.chunks(pages, 9000)
        self.assertEqual(parts[0][0], 1)
        self.assertEqual(parts[-1][1], 50)
        for (a, b), (c, _) in zip(parts, parts[1:]):
            self.assertEqual(b + 1, c)
        self.assertTrue(all(sum(len(p) for p in pages[a - 1:b]) <= 9000 * 1.15 for a, b in parts))

    def test_parse_pages(self):
        self.assertEqual(D.parse_pages("3,7-9 200 15-12", 120), [(3, 3), (7, 9), (12, 15)])
        self.assertEqual(D.parse_pages("abc", 10), [])

    def test_page_text_limit(self):
        doc = {"pages": ["a" * 2000] * 5}
        t = D.page_text(doc, 1, 5, limit=4500)
        self.assertIn("[pag. 1]", t)
        self.assertIn("chiedi le pagine 3-5", t)

    def test_search_finds_right_page(self):
        doc = {"pages": ["intro", "the EuroSAT dataset with 27000 images", "results on Akida"]}
        r = D.search(doc, "EuroSAT dataset")
        self.assertEqual(r[0]["page"], 2)

    def test_split_text_pages(self):
        pages = D.split_text_pages(("paragrafo " * 50 + "\n\n") * 100, size=3000)
        self.assertTrue(all(len(p) < 4600 for p in pages))
        self.assertGreater(len(pages), 5)

    def test_shared_names(self):
        a = {"name": "a", "pages": ["We run on Loihi and Loihi again. DAVIS346 camera. The method."]}
        b = {"name": "b", "pages": ["Loihi chip, DAVIS sensor, Loihi, DAVIS. Method here."]}
        s = D.shared_names([a, b])
        self.assertIn("Loihi", s)
        self.assertIn("DAVIS", s)
        self.assertNotIn("Method", s)


if __name__ == "__main__":
    unittest.main()

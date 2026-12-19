import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from library import DocumentSearch, FolderLibrary, passages

HEADER = "file,title,owner_role,version,effective_date,status,access,source_url\n"


def fake_embed(texts):
    """Three made-up topics, so meaning search can be tested without a model."""
    return [[t.lower().count(w) + 0.01 for w in ("leave", "exposure", "password")]
            for t in texts]


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        for name in ("policy", "legal", "risk"):
            (self.root / name).mkdir()
        (self.root / "policy/a.md").write_text("Client exposure is reviewed every day. " * 5)
        (self.root / "legal/secret.md").write_text("Exposure dispute with a client. " * 5)
        (self.root / "risk/unlisted.md").write_text("Exposure limits. " * 10)
        (self.root / "register.csv").write_text(
            HEADER + "policy/a.md,Exposure policy,Risk,2,2026-01-01,in force,open,\n"
            "legal/secret.md,Dispute note,Legal,1,,draft,restricted,\n",
            encoding="utf-8-sig")
        self.search = DocumentSearch(
            FolderLibrary(self.root), fake_embed, self.root / "cache", minimum=0.5)

    def test_only_listed_open_documents_are_served(self):
        listing = self.search.listing()
        self.assertEqual([d["title"] for d in listing["documents"]], ["Exposure policy"])
        self.assertEqual(listing["held_back"], 2)
        found = self.search.search("exposure")
        self.assertEqual({p["document"] for p in found["passages"]}, {"Exposure policy"})
        self.assertNotIn("Dispute", str(found))

    def test_passage_carries_version_status_and_page(self):
        passage = self.search.search("exposure")["passages"][0]
        self.assertEqual((passage["version"], passage["status"], passage["page"]),
                         ("2", "in force", 1))
        self.assertEqual(passage["cite"],
                         "Exposure policy (2), page 1, status: in force")

    def test_missing_status_shows_as_unknown(self):
        register = (self.root / "register.csv").read_text(encoding="utf-8-sig")
        (self.root / "register.csv").write_text(register.replace("in force", ""))
        self.assertEqual(self.search.listing()["documents"][0]["status"], "unknown")

    def test_nothing_found_is_said(self):
        for query in ("password rotation", "  "):
            self.assertFalse(self.search.search(query)["found"], query)

    def test_link_out_of_the_folder_is_not_followed(self):
        outside = tempfile.NamedTemporaryFile(suffix=".md")
        self.addCleanup(outside.close)
        (self.root / "risk/link.md").symlink_to(outside.name)
        with (self.root / "register.csv").open("a") as handle:
            handle.write("risk/link.md,Outside,Risk,1,,in force,open,\n")
        self.assertNotIn("Outside", str(self.search.listing()))

    def test_without_embeddings_words_are_used_and_it_is_said(self):
        def broken(texts):
            raise OSError("no model")
        search = DocumentSearch(FolderLibrary(self.root), broken, self.root / "c2")
        found = search.search("exposure reviewed")
        self.assertIn("words only", found["limit"])

    def test_long_page_is_split_with_overlap(self):
        parts = passages([" ".join(str(i) for i in range(400))])
        self.assertEqual(len(parts), 4)
        self.assertEqual(parts[1]["text"].split()[0], "120")


if __name__ == "__main__":
    unittest.main()

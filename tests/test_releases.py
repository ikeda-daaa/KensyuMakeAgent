from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from init_training import initialize_training
from releases import INDEX_NAME, read_index, register, show, verify


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.project = initialize_training(self.root, "course")
        for name in ("learner", "instructor"):
            with zipfile.ZipFile(self.project / f"output/{name}.zip", "w") as archive:
                archive.writestr("readme.txt", name)
        (self.project / "output/quality.md").write_text("表示確認待ち", encoding="utf-8")
        self.files = [("learner", "output/learner.zip"), ("instructor", "output/instructor.zip"),
                      ("quality", "output/quality.md")]

    def add(self, version="v1", latest=True, files=None):
        return register(self.root, "course", version, files or self.files, "表示確認待ち", latest=latest)

    def test_register_latest_keep_history_and_preserve_deliverables(self):
        original = (self.project / "output/learner.zip").read_bytes()
        self.add()
        self.add("v2", latest=False)
        data = read_index(self.project)
        self.assertEqual(data["latest"], "v1")
        self.assertEqual([entry["version"] for entry in data["releases"]], ["v1", "v2"])
        self.assertEqual(verify(self.project, data["releases"][0]), [])
        self.add("v3")
        self.assertEqual(read_index(self.project)["latest"], "v3")
        self.assertEqual((self.project / "output/learner.zip").read_bytes(), original)
        initialize_training(self.root, "course")
        self.assertEqual(read_index(self.project)["latest"], "v3")

    def test_missing_changed_and_no_automatic_fallback(self):
        self.add()
        self.add("v2")
        (self.project / "output/learner.zip").unlink()
        (self.project / "output/quality.md").write_text("changed", encoding="utf-8")
        errors = verify(self.project, read_index(self.project)["releases"][1])
        self.assertEqual(len(errors), 2)
        output = StringIO()
        with redirect_stdout(output):
            self.assertFalse(show(self.root, "course"))
        self.assertIn("要修正", output.getvalue())
        self.assertEqual(read_index(self.project)["latest"], "v2")

    def test_reject_duplicate_or_invalid_files_without_changing_index(self):
        self.add()
        index = self.project / INDEX_NAME
        original = index.read_bytes()
        with self.assertRaises(ValueError):
            self.add()
        for path in ("../quality.md", str(self.project / "output/quality.md"),
                     "input/quality.md", "output/missing.zip", "output/quality.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.add("bad", files=[("learner", path), *self.files[1:]])
            self.assertEqual(index.read_bytes(), original)
        (self.project / "output/broken.zip").write_bytes(b"bad zip")
        with self.assertRaises(zipfile.BadZipFile):
            self.add("bad", files=[("learner", "output/broken.zip"), *self.files[1:]])
        self.assertEqual(index.read_bytes(), original)

    def test_legacy_missing_index_and_bad_metadata(self):
        legacy = self.root / "workspace/legacy"
        legacy.mkdir(parents=True)
        output = StringIO()
        with redirect_stdout(output):
            show(self.root)
        self.assertIn("旧形式", output.getvalue())
        self.assertIn("未選定", output.getvalue())
        self.assertFalse((legacy / INDEX_NAME).exists())
        index = self.project / INDEX_NAME
        data = json.loads(index.read_text(encoding="utf-8"))
        data["latest"] = "missing-version"
        index.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            read_index(self.project)

    def test_incomplete_metadata_cannot_report_a_verified_release(self):
        self.add()
        index = self.project / INDEX_NAME
        data = read_index(self.project)
        data["releases"][0]["files"].pop(0)
        index.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            read_index(self.project)
        index.write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            read_index(self.project)


if __name__ == "__main__":
    unittest.main()

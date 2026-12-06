from pathlib import Path
import tempfile
import unittest

from pptx import Presentation
from generate import generate, parse_markdown, parse_source
from generate_manuscript import generate as generate_manuscript
from init_training import initialize_training


SAMPLE = """# スライド原稿

## 1. 到達目標
- 結果を確認する

### ノート
所要時間：5分
操作後の結果を説明する。

## 2. 振り返り
- 学んだことを共有する

### ノート
所要時間：3分
受講者に質問する。
"""

CODE_SAMPLE = """# スライド原稿

## 1. CSVを読み込む
- CSVを表として読み込む

```python
import pandas as pd
df = pd.read_csv("sales.csv")
print(df.head())
```

### ノート
所要時間：10分
読み込み結果を確認する。
"""


class GeneratorTests(unittest.TestCase):
    def test_round_trip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "slides.md"
            source.write_text(SAMPLE, encoding="utf-8")
            output = root / "nested" / "slides.pptx"
            self.assertEqual(generate(source, output), 2)
            deck = Presentation(output)
            self.assertEqual(len(deck.slides), 2)
            self.assertEqual(deck.slides[0].shapes[0].text, "到達目標")
            self.assertIn("結果を確認する", deck.slides[0].shapes[1].text)
            self.assertIn("所要時間：5分", deck.slides[0].notes_slide.notes_text_frame.text)
            self.assertIn("操作後の結果", deck.slides[0].notes_slide.notes_text_frame.text)
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                generate(source, output)
            self.assertEqual(output.read_bytes(), original)

    def test_reject_invalid_input(self):
        for text in (
            "", SAMPLE.replace("## 2.", "## 3."),
            SAMPLE.replace("- 結果を確認する", "普通の段落"),
            SAMPLE.replace("- 結果を確認する", "- " + "長" * 37),
            SAMPLE.replace("到達目標", "長" * 27),
            SAMPLE.replace("- 結果を確認する", "\n".join(["- 項目"] * 6)),
            SAMPLE.replace("所要時間：5分", ""),
            SAMPLE.replace("操作後の結果を説明する。", ""),
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_markdown(text)

    def test_invalid_source_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "bad.md"
            source.write_text("不正な原稿", encoding="utf-8")
            output = root / "new" / "slides.pptx"
            with self.assertRaises(ValueError):
                generate(source, output)
            self.assertFalse(output.parent.exists())

    def test_template_is_valid(self):
        source = Path(__file__).resolve().parents[1] / "templates/スライド原稿_template.md"
        slides = parse_markdown(source.read_text(encoding="utf-8"))
        self.assertEqual(len(slides), 2)
        self.assertEqual([slide.slide_type for slide in slides], ["表題", "実習コード"])

    def test_story_template_expands_intro_and_units(self):
        source = Path(__file__).resolve().parents[1] / "templates/講師原稿_template.md"
        slides = parse_source(source.read_text(encoding="utf-8"))
        self.assertEqual(len(slides), 17)
        self.assertEqual(slides[0].title, "PythonでCSVを集計する")
        self.assertEqual(slides[1].title, "社員行動憲章")
        self.assertEqual(slides[1].bullets, ["1", "2", "3"])
        self.assertEqual(slides[1].slide_type, "説明")
        self.assertEqual(slides[5].title, "U01｜用語：CSV")
        self.assertEqual(slides[7].title, "U01｜用語：列")
        self.assertEqual(slides[8].slide_type, "実習")
        self.assertIn("体験：講師デモ", slides[8].bullets[0])

    def test_story_charter_slide_has_numbers_without_bullet_prefix(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = Path(__file__).resolve().parents[1] / "templates/講師原稿_template.md"
            output = root / "story.pptx"
            self.assertEqual(generate(source, output), 17)
            deck = Presentation(output)
            charter_text = "\n".join(shape.text for shape in deck.slides[1].shapes if hasattr(shape, "text"))
            self.assertIn("社員行動憲章", charter_text)
            self.assertIn("1\n2\n3", charter_text)
            self.assertNotIn("・1", charter_text)

    def test_story_manuscript_has_intro_and_unit_headings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = Path(__file__).resolve().parents[1] / "templates/講師原稿_template.md"
            output = root / "story.docx"
            self.assertEqual(generate_manuscript(source, output), 17)
            from docx import Document

            text = "\n".join(paragraph.text for paragraph in Document(output).paragraphs)
            self.assertIn("スライド 02｜社員行動憲章", text)
            self.assertIn("スライド 06｜U01｜用語：CSV", text)
            self.assertIn("スライド 17｜U02｜次の用語へ", text)

    def test_story_charter_accepts_only_three_numbers(self):
        source = Path(__file__).resolve().parents[1] / "templates/講師原稿_template.md"
        invalid = source.read_text(encoding="utf-8").replace("- 3\n所要時間：5分", "- 3\n- 補足\n所要時間：5分")
        with self.assertRaises(ValueError):
            parse_source(invalid)

    def test_story_terms_require_meanings(self):
        source = Path(__file__).resolve().parents[1] / "templates/講師原稿_template.md"
        invalid = source.read_text(encoding="utf-8").replace(
            "用語：CSV＝カンマで区切った表形式のデータ、行＝1件分のデータ、列＝データの項目",
            "用語：CSV、行＝1件分のデータ、列＝データの項目",
        )
        with self.assertRaises(ValueError):
            parse_source(invalid)

    def test_slide_type_requires_code_for_code_practice(self):
        invalid = """# スライド原稿

<!-- 種類: 実習コード -->
## 1. コードを書く
- 課題に取り組む

### ノート
所要時間：10分
コードを実行する。
"""
        with self.assertRaises(ValueError):
            parse_markdown(invalid)

    def test_training_archive_has_input_and_output_without_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "templates").mkdir()
            (root / "templates/研修仕様_template.md").write_text("# 仕様", encoding="utf-8")
            project = initialize_training(root, "python-basic")
            self.assertTrue((project / "input").is_dir())
            self.assertTrue((project / "output").is_dir())
            self.assertTrue((project / "input/研修仕様.md").exists())
            self.assertTrue((project / "input/チャット記録.md").exists())
            self.assertTrue((project / "output/README.md").exists())
            custom = project / "input/チャット記録.md"
            custom.write_text("利用者の記録", encoding="utf-8")
            initialize_training(root, "python-basic")
            self.assertEqual(custom.read_text(encoding="utf-8"), "利用者の記録")
            with self.assertRaises(ValueError):
                initialize_training(root, "../unsafe")

    def test_code_block_is_rendered(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "code.md"
            source.write_text(CODE_SAMPLE, encoding="utf-8")
            slides = parse_markdown(CODE_SAMPLE)
            self.assertEqual(slides[0].code_blocks[0].language, "python")
            self.assertIn("pd.read_csv", slides[0].code_blocks[0].lines[1])
            output = root / "code.pptx"
            self.assertEqual(generate(source, output), 1)
            deck = Presentation(output)
            all_text = "\n".join(shape.text for shape in deck.slides[0].shapes if hasattr(shape, "text"))
            self.assertIn("pd.read_csv", all_text)

    def test_manuscript_has_slide_numbers_and_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "slides.md"
            source.write_text(CODE_SAMPLE + "\n## 2. 振り返り\n- 学んだことを確認する\n\n### ノート\n所要時間：3分\n最後に理解したことを一人ずつ共有してもらう。\n", encoding="utf-8")
            output = root / "講師用進行原稿.docx"
            self.assertEqual(generate_manuscript(source, output), 2)
            from docx import Document

            document = Document(output)
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
            self.assertIn("スライド 01｜CSVを読み込む", text)
            self.assertIn("スライド 02｜振り返り", text)
            self.assertIn("読み込み結果を確認する", text)
            self.assertIn("最後に理解したこと", text)
            with self.assertRaises(FileExistsError):
                generate_manuscript(source, output)


if __name__ == "__main__":
    unittest.main()

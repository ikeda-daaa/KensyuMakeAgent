from pathlib import Path
import tempfile
import unittest

from pptx import Presentation
from generate import generate, parse_markdown, plan_layout, validate_layout, Region, Slide, CodeBlock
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

    def test_layout_matrix_stays_inside_without_overlap(self):
        accepted = rejected = 0
        for bullet_count in range(6):
            for code_lines in range(1, 25):
                slide = Slide("本文とコード", bullets=["手順を確認する"] * bullet_count,
                              code_blocks=[CodeBlock("python", ["print('hello')"] * code_lines)])
                try:
                    regions = plan_layout(slide)
                except ValueError:
                    rejected += 1
                    continue
                accepted += 1
                validate_layout(list(regions.values()))
                self.assertLessEqual(regions["code"].y + regions["code"].h, 6.8)
                if bullet_count:
                    self.assertLess(regions["body"].y + regions["body"].h, regions["code"].y)
        self.assertGreater(accepted, 20)
        self.assertGreater(rejected, 20)

    def test_reject_overflow_before_creating_output(self):
        overflow = CODE_SAMPLE.replace("- CSVを表として読み込む", "\n".join(["- 手順を確認する"] * 5))
        overflow = overflow.replace('print(df.head())', "\n".join(["print('hello')"] * 15))
        long_line = CODE_SAMPLE.replace("import pandas as pd", "a = '" + "x" * 100 + "'")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for index, text in enumerate((overflow, long_line)):
                source = root / f"bad{index}.md"
                source.write_text(text, encoding="utf-8")
                output = root / "new" / "slides.pptx"
                with self.assertRaises(ValueError):
                    generate(source, output)
                self.assertFalse(output.parent.exists())

    def test_layout_rejects_overlap_and_bounds(self):
        for regions in ([Region("outside", 0, 7, 2, 1)],
                        [Region("a", 0, 0, 2, 2), Region("b", 1, 1, 2, 2)]):
            with self.assertRaises(ValueError):
                validate_layout(regions)

    def test_wide_latin_bullets_reserve_wrapped_lines(self):
        short = plan_layout(Slide("手順", bullets=["i" * 20]))["body"]
        wide = plan_layout(Slide("手順", bullets=["W" * 72]))["body"]
        self.assertGreater(wide.h, short.h)
        with self.assertRaises(ValueError):
            plan_layout(Slide("手順", bullets=["W" * 72] * 5))

    def test_break_is_only_an_undistorted_picture_with_notes(self):
        from PIL import Image
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        text = """<!-- 種類: 休憩 -->
## 1. 休憩
<!-- 画像: break.png -->
### ノート
所要時間：10分
再開時刻を案内する。
"""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            Image.new("RGB", (400, 200), "lightblue").save(root / "break.png")
            source = root / "break.md"
            source.write_text(text, encoding="utf-8")
            generate(source, root / "break.pptx")
            slide = Presentation(root / "break.pptx").slides[0]
            self.assertEqual(len(slide.shapes), 1)
            self.assertEqual(slide.shapes[0].shape_type, MSO_SHAPE_TYPE.PICTURE)
            self.assertAlmostEqual(slide.shapes[0].width / slide.shapes[0].height, 2, places=5)
            self.assertIn("再開時刻", slide.notes_slide.notes_text_frame.text)
            # The common CLI image works when an individual image is not specified.
            source.write_text(text.replace("<!-- 画像: break.png -->", ""), encoding="utf-8")
            generate(source, root / "common.pptx", break_image=root / "break.png")

    def test_break_missing_corrupt_or_text_leaves_no_output(self):
        text = "<!-- 種類: 休憩 -->\n## 1. 休憩\n{body}\n### ノート\n所要時間：10分\n再開案内。\n"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "broken.png").write_text("not an image", encoding="utf-8")
            for body in ("", "<!-- 画像: missing.png -->", "<!-- 画像: broken.png -->", "- 再開案内"):
                source = root / "bad.md"
                source.write_text(text.format(body=body), encoding="utf-8")
                with self.assertRaises(ValueError):
                    generate(source, root / "new/slides.pptx")
                self.assertFalse((root / "new").exists())


if __name__ == "__main__":
    unittest.main()

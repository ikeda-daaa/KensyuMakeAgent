"""Convert the documented training Markdown subset to PowerPoint."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import re
import unicodedata


@dataclass
class CodeBlock:
    language: str
    lines: list[str] = field(default_factory=list)


@dataclass
class Slide:
    title: str
    bullets: list[str] = field(default_factory=list)
    code_blocks: list[CodeBlock] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def parse_markdown(text: str) -> list[Slide]:
    slides: list[Slide] = []
    in_notes = False
    in_code = False
    code_language = ""
    code_lines: list[str] = []
    seen_header = False
    for line_no, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if in_code:
            if line == "```":
                slides[-1].code_blocks.append(CodeBlock(code_language, code_lines))
                in_code = False
                code_language = ""
                code_lines = []
            else:
                code_lines.append(raw.rstrip())
            continue
        heading = re.fullmatch(r"## (\d+)\. (.+)", line)
        if heading:
            if int(heading[1]) != len(slides) + 1:
                raise ValueError(f"行{line_no}: スライド番号は1から連続させてください")
            title = heading[2].strip()
            if width(title) > 52:
                raise ValueError(f"行{line_no}: タイトルが長すぎます（全角約26文字まで）")
            slides.append(Slide(title))
            in_notes = False
        elif line == "# スライド原稿" and not slides and not seen_header:
            seen_header = True
        elif not line:
            if in_notes:
                slides[-1].notes.append("")
        elif not slides:
            raise ValueError(f"行{line_no}: 最初に ## 1. タイトル を指定してください")
        elif line == "### ノート":
            if in_notes:
                raise ValueError(f"行{line_no}: ノート見出しが重複しています")
            in_notes = True
        elif in_notes:
            slides[-1].notes.append(raw)
        elif line.startswith("```") and not raw[:1].isspace():
            in_code = True
            code_language = line[3:].strip() or "text"
        elif line.startswith("- ") and not raw[:1].isspace():
            bullet = line[2:].strip()
            if not bullet or width(bullet) > 72:
                raise ValueError(f"行{line_no}: 本文は空にせず全角約36文字までにしてください")
            slides[-1].bullets.append(bullet)
        else:
            raise ValueError(f"行{line_no}: 本文は - で始まる箇条書きにしてください")
    if in_code:
        raise ValueError("閉じられていないコードブロックがあります")
    if not slides:
        raise ValueError("スライドがありません")
    for number, slide in enumerate(slides, 1):
        if not slide.bullets and not slide.code_blocks:
            raise ValueError(f"スライド{number}: 本文またはコードが必要です")
        if len(slide.bullets) > 5:
            raise ValueError(f"スライド{number}: 本文は最大5項目にしてください")
        if sum(len(block.lines) for block in slide.code_blocks) > 24:
            raise ValueError(f"スライド{number}: コードは24行以内にしてください。長いコードは配布資料へ分けてください")
        notes = "\n".join(slide.notes).strip()
        if not notes or not re.search(r"所要時間[：:]\s*\d+\s*分", notes):
            raise ValueError(f"スライド{number}: ノートに所要時間：数字分と説明を記載してください")
        if not re.sub(r"所要時間[：:]\s*\d+\s*分", "", notes).strip():
            raise ValueError(f"スライド{number}: ノートに説明を記載してください")
    return slides


def generate(source: Path, destination: Path) -> int:
    if destination.suffix.lower() != ".pptx":
        raise ValueError("出力ファイルの拡張子は .pptx にしてください")
    if destination.exists():
        raise FileExistsError(f"既存ファイルを保護しました: {destination}")
    slides = parse_markdown(source.read_text(encoding="utf-8-sig"))
    from io import BytesIO
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)

    def textbox(slide, x, y, w, h, lines, size, color, bold=False, font_name="Meiryo"):
        frame = slide.shapes.add_textbox(
            Inches(x), Inches(y), Inches(w), Inches(h)
        ).text_frame
        frame.word_wrap = True
        for index, text in enumerate(lines):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.text = text
            paragraph.space_after = Pt(18)
            paragraph.font.name = font_name
            paragraph.font.size = Pt(size)
            paragraph.font.bold = bold
            paragraph.font.color.rgb = RGBColor.from_string(color)

    for index, content in enumerate(slides, 1):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        textbox(slide, 0.7, 0.5, 11.9, 0.8, [content.title], 28, "17365D", True)
        bullet_height = 1.55 if content.bullets and content.code_blocks else 4.9
        if content.bullets:
            textbox(slide, 0.9, 1.55, 11.5, bullet_height,
                    ["・" + bullet for bullet in content.bullets], 22, "202C3A")
        if content.code_blocks:
            code_text = "\n\n".join("\n".join(block.lines) for block in content.code_blocks)
            code_y = 3.0 if content.bullets else 1.55
            code_height = 4.55 if content.bullets else 5.0
            from pptx.enum.shapes import MSO_SHAPE
            box = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE,
                Inches(0.9), Inches(code_y), Inches(11.5), Inches(code_height),
            )
            box.fill.solid()
            box.fill.fore_color.rgb = RGBColor.from_string("16243A")
            box.line.color.rgb = RGBColor.from_string("4C6A8A")
            textbox(slide, 1.15, code_y + 0.18, 10.9, code_height - 0.35,
                    [code_text], 15, "F5F7FA", False, "Consolas")
        textbox(slide, 11.8, 7.0, 0.8, 0.3, [str(index)], 11, "596675")
        slide.notes_slide.notes_text_frame.text = "\n".join(content.notes).strip()
    buffer = BytesIO()
    presentation.save(buffer)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also protects against a file appearing after the initial check.
    with destination.open("xb") as stream:
        stream.write(buffer.getvalue())
    return len(slides)


def main() -> int:
    parser = argparse.ArgumentParser(description="研修原稿からPowerPointを生成")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        count = generate(args.input, args.output)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"生成できませんでした: {error}\n")
    print(f"{count}枚を生成しました: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

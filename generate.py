"""Convert the documented training Markdown subset to PowerPoint."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import re
import unicodedata

SLIDE_TYPE_ALIASES = {
    "表題": "表題",
    "タイトル": "表題",
    "自己紹介": "自己紹介",
    "アジェンダ": "アジェンダ",
    "目次": "アジェンダ",
    "章の切り替え": "章区切り",
    "章区切り": "章区切り",
    "説明": "説明",
    "説明用": "説明",
    "デモ": "デモ",
    "画面説明": "デモ",
    "実習用のコード記載あり": "実習コード",
    "実習コード": "実習コード",
    "コード実習": "実習コード",
    "実習": "実習",
    "実習用": "実習",
    "注意": "注意",
    "トラブル対応": "注意",
    "成果発表": "成果発表",
    "まとめ": "まとめ",
    "質疑応答": "質疑応答",
    "Q&A": "質疑応答",
    "休憩": "休憩",
}


@dataclass
class CodeBlock:
    language: str
    lines: list[str] = field(default_factory=list)


@dataclass
class Slide:
    title: str
    slide_type: str = "説明"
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
    pending_type: str | None = None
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
        type_comment = re.fullmatch(r"<!--\s*(?:種類|type)\s*:\s*(.+?)\s*-->", line, re.IGNORECASE)
        if type_comment:
            raw_type = type_comment[1]
            slide_type = SLIDE_TYPE_ALIASES.get(raw_type)
            if slide_type is None:
                allowed = "、".join(sorted(set(SLIDE_TYPE_ALIASES.values())))
                raise ValueError(f"行{line_no}: 未対応のスライド種類です。使用可能: {allowed}")
            if slides and not in_notes and not slides[-1].bullets and not slides[-1].code_blocks:
                slides[-1].slide_type = slide_type
            elif slides and not in_notes:
                slides[-1].slide_type = slide_type
            else:
                pending_type = slide_type
            continue
        if heading:
            if int(heading[1]) != len(slides) + 1:
                raise ValueError(f"行{line_no}: スライド番号は1から連続させてください")
            title = heading[2].strip()
            if width(title) > 52:
                raise ValueError(f"行{line_no}: タイトルが長すぎます（全角約26文字まで）")
            slides.append(Slide(title, pending_type or "説明"))
            pending_type = None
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
        if slide.slide_type == "実習コード" and not slide.code_blocks:
            raise ValueError(f"スライド{number}: 実習コードにはコードブロックが必要です")
        if slide.slide_type not in {"表題", "休憩"} and not slide.bullets and not slide.code_blocks:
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


def parse_source(text: str) -> list[Slide]:
    """Parse either the legacy slide Markdown or the story-first manuscript."""
    if re.search(r"(?m)^#\s+講師原稿\s*$", text.lstrip("\ufeff")):
        from story import story_to_slides

        return story_to_slides(text)
    return parse_markdown(text)


def generate(source: Path, destination: Path) -> int:
    if destination.suffix.lower() != ".pptx":
        raise ValueError("出力ファイルの拡張子は .pptx にしてください")
    if destination.exists():
        raise FileExistsError(f"既存ファイルを保護しました: {destination}")
    slides = parse_source(source.read_text(encoding="utf-8-sig"))
    from io import BytesIO
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Inches, Pt

    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)

    def textbox(slide, x, y, w, h, lines, size, color, bold=False, font_name="Meiryo", alignment=None):
        frame = slide.shapes.add_textbox(
            Inches(x), Inches(y), Inches(w), Inches(h)
        ).text_frame
        frame.word_wrap = True
        for index, text in enumerate(lines):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.text = text
            if alignment is not None:
                paragraph.alignment = alignment
            paragraph.space_after = Pt(18)
            paragraph.font.name = font_name
            paragraph.font.size = Pt(size)
            paragraph.font.bold = bold
            paragraph.font.color.rgb = RGBColor.from_string(color)

    def accent_box(slide, x, y, w, h, color):
        box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                     Inches(x), Inches(y), Inches(w), Inches(h))
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor.from_string(color)
        box.line.fill.background()
        return box

    for index, content in enumerate(slides, 1):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        from pptx.enum.text import PP_ALIGN
        if content.slide_type == "表題":
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor.from_string("17365D")
            textbox(slide, 1.0, 2.4, 11.3, 1.3, [content.title], 34, "FFFFFF", True, alignment=PP_ALIGN.CENTER)
            if content.bullets:
                textbox(slide, 1.5, 4.1, 10.3, 1.2, content.bullets, 22, "DCEBFA", alignment=PP_ALIGN.CENTER)
        elif content.title == "社員行動憲章":
            textbox(slide, 0.7, 0.7, 11.9, 0.8, [content.title], 28, "17365D", True)
            textbox(slide, 2.2, 2.0, 8.9, 4.5, content.bullets, 32, "202C3A", True, alignment=PP_ALIGN.CENTER)
        elif content.slide_type == "休憩":
            accent_box(slide, 0.0, 0.0, 13.333, 7.5, "EAF4F4")
            textbox(slide, 1.0, 2.6, 11.3, 1.2, [content.title], 36, "176B87", True, alignment=PP_ALIGN.CENTER)
            textbox(slide, 1.5, 4.2, 10.3, 0.8, content.bullets or ["再開時刻を確認してください"], 20, "2D4A5A", alignment=PP_ALIGN.CENTER)
        else:
            title_color = {"章区切り": "FFFFFF", "まとめ": "176B87", "注意": "A4491B", "成果発表": "5E3A8A"}.get(content.slide_type, "17365D")
            if content.slide_type == "章区切り":
                accent_box(slide, 0.0, 0.0, 13.333, 7.5, "17365D")
                textbox(slide, 1.0, 2.7, 11.3, 1.1, [content.title], 32, title_color, True, alignment=PP_ALIGN.CENTER)
            else:
                textbox(slide, 0.7, 0.5, 11.9, 0.8, [content.title], 28, title_color, True)
            bullet_height = 1.55 if content.bullets and content.code_blocks else 4.9
            body_y = 1.55
            if content.bullets:
                if content.slide_type in {"実習", "実習コード"}:
                    accent_box(slide, 0.72, 1.42, 11.85, bullet_height + 0.2, "FFF4E5" if content.slide_type == "実習" else "EAF2FF")
                    body_y = 1.62
                textbox(slide, 0.9, body_y, 11.5, bullet_height,
                        ["・" + bullet for bullet in content.bullets], 22, "202C3A")
        if content.code_blocks:
            code_text = "\n\n".join("\n".join(block.lines) for block in content.code_blocks)
            code_y = 3.0 if content.bullets else 1.55
            code_height = 4.55 if content.bullets else 5.0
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

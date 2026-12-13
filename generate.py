"""Convert the documented training Markdown subset to PowerPoint."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import math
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
    image: str | None = None


@dataclass(frozen=True)
class Region:
    name: str
    x: float
    y: float
    w: float
    h: float


SLIDE_WIDTH = 13.333
SLIDE_HEIGHT = 7.5
CONTENT_BOTTOM = 6.8
BODY_LINE_PT = 33
CODE_LINE_PT = 18


def code_text(slide: Slide) -> str:
    return "\n\n".join("\n".join(block.lines) for block in slide.code_blocks).expandtabs(4)


def text_height(lines: list[str], size: int, box_width: float,
                line_height: int, gap: int = 9, monospace: bool = False) -> float:
    available = box_width * 72 - 11.52  # 左右の余白0.08インチ
    # Proportional Latin glyphs such as W can be almost full-width in Meiryo.
    # Reserve 1.25 em for non-CJK glyphs: Meiryo W can exceed one em.
    count = sum(max(1, math.ceil((width(line) * size * .62 if monospace else
                                 sum(1 if unicodedata.east_asian_width(c) in "WF" else 1.25 for c in line) * size) / available))
                for line in lines)
    return (count * line_height + max(0, len(lines) - 1) * gap + 7.2) / 72


def validate_layout(regions: list[Region]) -> None:
    """本文・コード・タイトル・ページ番号の範囲と重なりを検証する。"""
    for r in regions:
        if min(r.x, r.y, r.w, r.h) < 0 or r.x + r.w > SLIDE_WIDTH + 0.001 or r.y + r.h > SLIDE_HEIGHT + 0.001:
            raise ValueError(f"{r.name}がスライドの範囲を超えます。内容を分割してください")
    for i, a in enumerate(regions):
        for b in regions[i + 1:]:
            if min(a.x + a.w, b.x + b.w) > max(a.x, b.x) + 0.001 and min(a.y + a.h, b.y + b.h) > max(a.y, b.y) + 0.001:
                raise ValueError(f"{a.name}と{b.name}が重なります。内容を分割してください")


def plan_layout(slide: Slide) -> dict[str, Region]:
    if slide.slide_type == "休憩":
        return {"image": Region("image", 0, 0, SLIDE_WIDTH, SLIDE_HEIGHT)}
    cover = slide.slide_type == "表題"
    chapter = slide.slide_type == "章区切り"
    title_size = 34 if cover else 32 if chapter else 28
    title_y = 1.4 if cover else 0.5
    title_h = text_height([slide.title], title_size, 11.55, math.ceil(title_size * 1.5), gap=0)
    layout = {"title": Region("title", .9, title_y, 11.55, title_h)}
    y = max(3.3, title_y + title_h + .3) if cover else max(1.55, title_y + title_h + .2)
    if slide.bullets:
        h = text_height(["・" + v for v in slide.bullets], 22, 11.55, BODY_LINE_PT)
        layout["body"] = Region("body", .9, y, 11.55, h)
        y += h + .2
    if slide.code_blocks:
        lines = code_text(slide).split("\n")
        # コードは折り返して意味を変えず、長い行は生成前に拒否する。
        available = (11.55 - .3) * 72 - 11.52
        if any(width(line) * 15 * .62 > available for line in lines):
            raise ValueError("コードの1行が長すぎます。短い行か配布資料へ分けてください")
        h = text_height(lines, 15, 11.25, CODE_LINE_PT, gap=0, monospace=True) + .3
        layout["code"] = Region("code", .9, y, 11.55, h)
        y += h
    if y > CONTENT_BOTTOM + .001:
        raise ValueError("本文とコードが表示領域に収まりません。文字サイズを縮めずスライドを分割してください")
    layout["page"] = Region("page", 11.8, 6.95, .8, .4)
    validate_layout(list(layout.values()))
    return layout


def width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def parse_markdown(text: str) -> list[Slide]:
    slides: list[Slide] = []
    in_notes = False
    in_code = False
    code_language = ""
    code_lines: list[str] = []
    pending_type: str | None = None
    pending_image: str | None = None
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
        image_comment = re.fullmatch(r"<!--\s*(?:画像|image)\s*:\s*(.+?)\s*-->", line, re.IGNORECASE)
        if image_comment:
            if slides and not in_notes:
                if slides[-1].image:
                    raise ValueError(f"行{line_no}: 画像指定が重複しています")
                slides[-1].image = image_comment[1]
            else:
                if pending_image:
                    raise ValueError(f"行{line_no}: 画像指定が重複しています")
                pending_image = image_comment[1]
            continue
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
            slides.append(Slide(title, pending_type or "説明", image=pending_image))
            pending_type = None
            pending_image = None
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
    if pending_image:
        raise ValueError("画像指定に対応するスライドがありません")
    for number, slide in enumerate(slides, 1):
        if slide.slide_type == "休憩" and (slide.bullets or slide.code_blocks):
            raise ValueError(f"スライド{number}: 休憩は画像のみです。案内や再開時刻はノートへ移してください")
        if slide.image and slide.slide_type != "休憩":
            raise ValueError(f"スライド{number}: この画像指定は休憩スライド専用です")
        if slide.code_blocks and slide.slide_type in {"表題", "章区切り"}:
            raise ValueError(f"スライド{number}: コードは説明または実習コードのスライドへ分けてください")
        if slide.slide_type == "実習コード" and not slide.code_blocks:
            raise ValueError(f"スライド{number}: 実習コードにはコードブロックが必要です")
        if slide.slide_type not in {"表題", "休憩"} and not slide.bullets and not slide.code_blocks:
            raise ValueError(f"スライド{number}: 本文またはコードが必要です")
        if len(slide.bullets) > 5:
            raise ValueError(f"スライド{number}: 本文は最大5項目にしてください")
        if sum(len(block.lines) for block in slide.code_blocks) > 24:
            raise ValueError(f"スライド{number}: コードは24行以内にしてください。長いコードは配布資料へ分けてください")
        if slide.code_blocks and not code_text(slide).strip():
            raise ValueError(f"スライド{number}: 空のコードブロックは使えません")
        notes = "\n".join(slide.notes).strip()
        if not notes or not re.search(r"所要時間[：:]\s*\d+\s*分", notes):
            raise ValueError(f"スライド{number}: ノートに所要時間：数字分と説明を記載してください")
        if not re.sub(r"所要時間[：:]\s*\d+\s*分", "", notes).strip():
            raise ValueError(f"スライド{number}: ノートに説明を記載してください")
    return slides


def generate(source: Path, destination: Path, *, break_image: Path | None = None) -> int:
    if destination.suffix.lower() != ".pptx":
        raise ValueError("出力ファイルの拡張子は .pptx にしてください")
    if destination.exists():
        raise FileExistsError(f"既存ファイルを保護しました: {destination}")
    slides = parse_markdown(source.read_text(encoding="utf-8-sig"))
    layouts = []
    images: dict[int, Path] = {}
    from PIL import Image
    for number, content in enumerate(slides, 1):
        try:
            layouts.append(plan_layout(content))
            if content.slide_type == "休憩":
                image_path = (source.parent / content.image) if content.image else break_image
                if image_path is None:
                    raise ValueError("休憩画像を <!-- 画像: パス --> または --break-image で明示してください")
                with Image.open(image_path) as picture:
                    if picture.format not in {"PNG", "JPEG"}:
                        raise ValueError("休憩画像はPNGまたはJPEGにしてください")
                    picture.verify()
                images[number] = image_path
        except (OSError, ValueError) as error:
            raise ValueError(f"スライド{number}: {error}") from error
    from io import BytesIO
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Inches, Pt

    presentation = Presentation()
    presentation.slide_width = Inches(SLIDE_WIDTH)
    presentation.slide_height = Inches(SLIDE_HEIGHT)

    def textbox(slide, x, y, w, h, lines, size, color, bold=False, font_name="Meiryo", alignment=None, name="", line_height=None, gap=9):
        shape = slide.shapes.add_textbox(
            Inches(x), Inches(y), Inches(w), Inches(h)
        )
        shape.name = name or shape.name
        frame = shape.text_frame
        frame.word_wrap = font_name != "Consolas"
        frame.margin_left = frame.margin_right = Inches(.08)
        frame.margin_top = frame.margin_bottom = Inches(.05)
        for index, text in enumerate(lines):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.text = text
            paragraph.space_before = Pt(0)
            paragraph.space_after = Pt(gap if index < len(lines) - 1 else 0)
            paragraph.line_spacing = Pt(line_height or math.ceil(size * 1.5))
            if alignment is not None:
                paragraph.alignment = alignment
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
        box.adjustments[0] = .03  # Keep text inside the colored area near the corners.
        return box

    for index, content in enumerate(slides, 1):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        from pptx.enum.text import PP_ALIGN
        layout = layouts[index - 1]
        if content.slide_type == "休憩":
            # Fit the complete illustration without stretching or cropping it.
            with Image.open(images[index]) as picture:
                scale = min(SLIDE_WIDTH / picture.width, SLIDE_HEIGHT / picture.height)
                w, h = picture.width * scale, picture.height * scale
            slide.shapes.add_picture(str(images[index]), Inches((SLIDE_WIDTH - w) / 2),
                                    Inches((SLIDE_HEIGHT - h) / 2), width=Inches(w), height=Inches(h))
            slide.notes_slide.notes_text_frame.text = "\n".join(content.notes).strip()
            continue
        if content.slide_type in {"表題", "章区切り"}:
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor.from_string("17365D")
        for name, region in layout.items():
            args = (slide, region.x, region.y, region.w, region.h)
            dark = content.slide_type in {"表題", "章区切り"}
            if name == "title":
                size = 34 if content.slide_type == "表題" else 32 if dark else 28
                color = "FFFFFF" if dark else {"まとめ": "176B87", "注意": "A4491B", "成果発表": "5E3A8A"}.get(content.slide_type, "17365D")
                textbox(*args, [content.title], size, color, True,
                        alignment=PP_ALIGN.CENTER if dark else None, name=name)
            elif name == "body":
                if content.slide_type in {"実習", "実習コード"}:
                    accent_box(slide, region.x, region.y, region.w, region.h, "EAF2FF").name = "body-background"
                textbox(*args, ["・" + bullet for bullet in content.bullets], 22,
                        "DCEBFA" if dark else "202C3A", name=name, line_height=BODY_LINE_PT)
            elif name == "code":
                accent_box(slide, region.x, region.y, region.w, region.h, "16243A").name = "code-background"
                textbox(slide, region.x + .15, region.y + .15, region.w - .3, region.h - .3,
                        [code_text(content)], 15, "F5F7FA", font_name="Consolas", name=name,
                        line_height=CODE_LINE_PT, gap=0)
            else:
                textbox(*args, [str(index)], 11, "DCEBFA" if dark else "596675", name=name)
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
    parser.add_argument("--break-image", type=Path, help="休憩用PNG/JPEG。個別の画像指定がある場合はそちらを使用")
    args = parser.parse_args()
    try:
        count = generate(args.input, args.output, break_image=args.break_image)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"生成できませんでした: {error}\n")
    print(f"{count}枚を生成しました: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

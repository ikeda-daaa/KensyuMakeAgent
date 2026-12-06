"""Create a Word manuscript for instructors from the slide Markdown source."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from generate import Slide, parse_source


DURATION_RE = re.compile(r"所要時間[：:]\s*(\d+)\s*分")


def _duration(notes: str) -> str:
    match = DURATION_RE.search(notes)
    return f"{match.group(1)}分" if match else "未指定"


def _note_paragraphs(notes: list[str]) -> list[str]:
    """Return prose paragraphs while removing the duration metadata line."""
    text = "\n".join(notes).strip()
    text = DURATION_RE.sub("", text).strip()
    return [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]


def _set_cell_shading(cell, fill: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def _set_cell_borders(table, color: str = "D9D9D9") -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    properties = table._tbl.tblPr
    borders = properties.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        properties.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def _style_document(document) -> None:
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    section = document.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Meiryo"
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.15
    for style_name, size in (("Title", 22), ("Heading 1", 16), ("Heading 2", 12)):
        style = styles[style_name]
        style.font.name = "Meiryo"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(12 if style_name != "Title" else 0)
        style.paragraph_format.space_after = Pt(6)
        # The built-in Title style may contain a colored bottom border. Remove it
        # so the document title stays plain black and portable across Word renderers.
        p_pr = style._element.get_or_add_pPr()
        for border in list(p_pr):
            if border.tag == qn("w:pBdr"):
                p_pr.remove(border)


def _add_code(document, slide: Slide) -> None:
    from docx.shared import Pt

    for block in slide.code_blocks:
        label = document.add_paragraph()
        label.add_run(f"コード（{block.language or 'text'}）").bold = True
        code = document.add_paragraph()
        code.style = document.styles["No Spacing"]
        code.paragraph_format.left_indent = Pt(10)
        code.paragraph_format.space_after = Pt(8)
        run = code.add_run("\n".join(block.lines))
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)


def _add_slide(document, number: int, slide: Slide) -> None:
    from docx.shared import Pt

    if number > 1:
        document.add_page_break()
    heading = document.add_heading(f"スライド {number:02d}｜{slide.title}", level=1)
    heading.paragraph_format.keep_with_next = True

    info = document.add_table(rows=2, cols=2)
    info.autofit = False
    info.columns[0].width = Pt(90)
    info.columns[1].width = Pt(390)
    rows = (("種類", slide.slide_type), ("所要時間", _duration("\n".join(slide.notes))))
    for row, (label, value) in zip(info.rows, rows):
        row.cells[0].text = label
        row.cells[1].text = value
        _set_cell_shading(row.cells[0], "D9EAF7")
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(2)
    _set_cell_borders(info)

    document.add_heading("スライドに表示する内容", level=2)
    if slide.bullets:
        for bullet in slide.bullets:
            document.add_paragraph(bullet, style="List Bullet")
    else:
        document.add_paragraph("（表示する箇条書きはありません）")
    _add_code(document, slide)

    document.add_heading("講師用原稿", level=2)
    paragraphs = _note_paragraphs(slide.notes)
    if paragraphs:
        for paragraph in paragraphs:
            document.add_paragraph(paragraph)
    else:
        document.add_paragraph("このスライドの要点を説明し、受講者の理解を確認してから次へ進みます。")

    document.add_heading("進行チェック", level=2)
    document.add_paragraph("スライドの要点を説明し、質問や操作結果を確認してから次のスライドへ進む。", style="List Bullet")


def generate(source: Path, destination: Path) -> int:
    """Generate a .docx manuscript and return the slide count."""
    if destination.suffix.lower() != ".docx":
        raise ValueError("出力ファイルの拡張子は .docx にしてください")
    if destination.exists():
        raise FileExistsError(f"既存ファイルを保護しました: {destination}")

    slides = parse_source(source.read_text(encoding="utf-8-sig"))
    from docx import Document

    destination.parent.mkdir(parents=True, exist_ok=True)
    document = Document()
    _style_document(document)
    document.core_properties.title = "講師用進行原稿"
    document.core_properties.subject = "スライド番号対応の研修講師原稿"
    document.add_paragraph("講師用進行原稿", style="Title")
    document.add_paragraph(
        "この原稿は、スライドを見せながら講師が自然に説明するための進行用資料です。"
        "各セクションの見出しに対応するスライド番号を記載しています。"
    )
    document.add_paragraph("スライドと原稿を分けることで、スライドは簡潔に、説明は受講者に合わせて自然に調整できます。")
    document.add_heading("使い方", level=2)
    document.add_paragraph("スライド番号をPowerPointと照合し、所要時間と講師用原稿を確認しながら進行してください。", style="List Bullet")
    document.add_paragraph("受講者の反応や質問に応じて、原稿の言い回しを調整して構いません。", style="List Bullet")
    for number, slide in enumerate(slides, 1):
        _add_slide(document, number, slide)
    document.save(destination)
    return len(slides)


def main() -> None:
    parser = argparse.ArgumentParser(description="講師原稿またはスライド原稿から講師用Word原稿を生成します")
    parser.add_argument("--input", type=Path, required=True, help="講師原稿Markdownまたは従来形式のスライド原稿Markdown")
    parser.add_argument("--output", type=Path, required=True, help="出力するWordファイル")
    args = parser.parse_args()
    count = generate(args.input, args.output)
    print(f"生成しました: {args.output}（{count}枚分）")


if __name__ == "__main__":
    main()

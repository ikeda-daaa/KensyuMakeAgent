"""Parse the story-first instructor manuscript format into slide objects."""
from __future__ import annotations

from dataclasses import dataclass, field
import re


FIELD_NAMES = {"タイトル", "所要時間", "用語", "前提", "体験", "確認", "接続", "ヒント", "再試行"}
INTRO_ORDER = ("表題", "社員行動憲章", "講師自己紹介", "受講者自己紹介", "目的・到達目標")
DURATION_RE = re.compile(r"^(\d+)\s*分$")
UNIT_RE = re.compile(r"^学習単位\s+(U\d+)[｜|]\s*(.+)$")


@dataclass
class StorySection:
    name: str
    group: str
    line_no: int
    fields: dict[str, str] = field(default_factory=dict)
    bullets: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    code_language: str = ""
    code_lines: list[str] = field(default_factory=list)


@dataclass
class Story:
    intro: list[StorySection]
    units: list[StorySection]


def _parse_section(section: StorySection, lines: list[str]) -> None:
    notes_mode = False
    in_code = False
    for raw in lines:
        line = raw.strip()
        if in_code:
            if line == "```":
                in_code = False
            else:
                section.code_lines.append(raw.rstrip())
            continue
        if line.startswith("```"):
            in_code = True
            section.code_language = line[3:].strip() or "text"
            continue
        if not line:
            if notes_mode:
                section.notes.append("")
            continue
        field_match = re.fullmatch(r"(タイトル|所要時間|用語|前提|体験|確認|接続|ヒント|再試行)\s*[：:]\s*(.*)", line)
        if field_match:
            section.fields[field_match[1]] = field_match[2].strip()
            notes_mode = False
            continue
        note_match = re.match(r"^(?:講師原稿|原稿)\s*[：:]\s*(.*)$", line)
        if note_match:
            notes_mode = True
            if note_match[1].strip():
                section.notes.append(note_match[1].strip())
            continue
        if line.startswith("- "):
            if notes_mode:
                section.notes.append(raw.rstrip())
            else:
                section.bullets.append(line[2:].strip())
            continue
        if notes_mode:
            section.notes.append(raw.rstrip())
            continue
        raise ValueError(f"行{section.line_no}: 項目名、箇条書き、原稿、コードブロックのいずれかを指定してください")
    if in_code:
        raise ValueError(f"行{section.line_no}: コードブロックが閉じられていません")


def parse_story(text: str) -> Story:
    lines = text.lstrip("\ufeff").splitlines()
    if not any(line.strip() == "# 講師原稿" for line in lines[:3]):
        raise ValueError("ストーリー原稿の先頭に # 講師原稿 を指定してください")

    sections: list[StorySection] = []
    group = ""
    current: StorySection | None = None
    body: list[str] = []

    def finish() -> None:
        nonlocal current, body
        if current is not None:
            _parse_section(current, body)
            sections.append(current)
        current = None
        body = []

    for line_no, raw in enumerate(lines, 1):
        line = raw.strip()
        group_match = re.fullmatch(r"##\s+(導入|学習単位)", line)
        if group_match:
            finish()
            group = group_match[1]
            continue
        heading = re.fullmatch(r"###\s+(.+)", line)
        if heading:
            finish()
            name = heading[1].strip()
            if not group:
                raise ValueError(f"行{line_no}: ## 導入 または ## 学習単位 の後に項目を指定してください")
            current = StorySection(name=name, group=group, line_no=line_no)
            continue
        if current is not None:
            body.append(raw)
        elif line and line != "# 講師原稿" and not line.startswith("<!--"):
            raise ValueError(f"行{line_no}: セクションの外に本文があります")
    finish()

    intro = [section for section in sections if section.group == "導入"]
    units = [section for section in sections if section.group == "学習単位"]
    if [section.name for section in intro] != list(INTRO_ORDER):
        expected = "、".join(INTRO_ORDER)
        actual = "、".join(section.name for section in intro) or "なし"
        raise ValueError(f"導入項目は順番どおりに指定してください（期待: {expected}、実際: {actual}）")
    if not units:
        raise ValueError("学習単位を1つ以上指定してください")
    for section in intro:
        _validate_section(section, is_unit=False)
    for index, section in enumerate(units, 1):
        match = UNIT_RE.fullmatch(section.name)
        if match is None or match[1] != f"U{index:02d}":
            raise ValueError(f"行{section.line_no}: 学習単位は U01 から連続させてください")
        section.fields["単位タイトル"] = match[2].strip()
        _validate_section(section, is_unit=True)
    return Story(intro=intro, units=units)


def _validate_section(section: StorySection, *, is_unit: bool) -> None:
    duration = section.fields.get("所要時間", "")
    if DURATION_RE.fullmatch(duration) is None:
        raise ValueError(f"行{section.line_no}: 所要時間は「20分」の形式で指定してください")
    if not section.notes or not "".join(section.notes).strip():
        raise ValueError(f"行{section.line_no}: 講師原稿を指定してください")
    if len(section.code_lines) > 24:
        raise ValueError(f"行{section.line_no}: コードは24行以内にしてください")
    if section.name == "表題" and not section.fields.get("タイトル"):
        raise ValueError(f"行{section.line_no}: 表題にはタイトルを指定してください")
    if section.name == "社員行動憲章" and section.bullets != ["1", "2", "3"]:
        raise ValueError(f"行{section.line_no}: 社員行動憲章の本文は1、2、3だけにしてください")
    if is_unit:
        required = ("用語", "前提", "体験", "確認", "接続", "ヒント", "再試行")
        missing = [name for name in required if not section.fields.get(name)]
        if missing:
            raise ValueError(f"行{section.line_no}: 学習単位に不足している項目があります: {', '.join(missing)}")
        _term_entries(section.fields["用語"])


def _notes(section: StorySection, prefix: str = "") -> str:
    body = "\n".join(section.notes).strip()
    if prefix:
        body = f"{prefix}{body}"
    return f"所要時間：{section.fields['所要時間']}\n{body}".strip()


def _term_entries(value: str) -> list[tuple[str, str]]:
    """Parse 「用語＝意味、用語＝意味」 entries."""
    entries: list[tuple[str, str]] = []
    for raw_entry in re.split(r"[、,，;；]", value):
        entry = raw_entry.strip()
        if not entry:
            continue
        match = re.fullmatch(r"(.+?)\s*[＝=:：]\s*(.+)", entry)
        if match is None:
            raise ValueError(f"用語は「用語＝意味」の形式で指定してください: {entry}")
        entries.append((match[1].strip(), match[2].strip()))
    if not entries:
        raise ValueError("用語を1つ以上指定してください")
    return entries


def _add_slide_markdown(lines: list[str], number: int, title: str, slide_type: str, bullets: list[str], notes: str, section: StorySection | None = None) -> None:
    lines.append(f"<!-- 種類: {slide_type} -->")
    lines.append(f"## {number}. {title}")
    for bullet in bullets:
        lines.append(f"- {bullet}")
    if section is not None and section.code_lines:
        lines.append("")
        lines.append(f"```{section.code_language or 'text'}")
        lines.extend(section.code_lines)
        lines.append("```")
    lines.extend(["", "### ノート", notes, ""])


def story_to_slides(text: str):
    """Convert a story manuscript into the legacy Slide objects."""
    story = parse_story(text)
    from generate import parse_markdown

    markdown: list[str] = ["# スライド原稿", ""]
    number = 1
    for section in story.intro:
        title = section.fields.get("タイトル") or section.name
        if section.name == "社員行動憲章":
            title = "社員行動憲章"
            bullets = ["1", "2", "3"]
            slide_type = "説明"
        elif section.name == "講師自己紹介":
            bullets = section.bullets or ["講師の経験と担当範囲を共有する"]
            slide_type = "自己紹介"
        elif section.name == "受講者自己紹介":
            bullets = section.bullets or ["経験や期待を共有する"]
            slide_type = "自己紹介"
        elif section.name == "目的・到達目標":
            bullets = section.bullets or ["研修の目的と到達目標を確認する"]
            slide_type = "アジェンダ"
        else:
            bullets = section.bullets
            slide_type = "表題"
        _add_slide_markdown(markdown, number, title, slide_type, bullets, _notes(section))
        number += 1

    for unit in story.units:
        unit_match = UNIT_RE.fullmatch(unit.name)
        assert unit_match is not None
        unit_id = unit_match[1]
        for term, meaning in _term_entries(unit.fields["用語"]):
            _add_slide_markdown(
                markdown,
                number,
                f"{unit_id}｜用語：{term}",
                "説明",
                [f"用語：{term}", f"意味：{meaning}"],
                _notes(unit, f"「{term}」が何を指す言葉かを説明し、前提を確認する。"),
            )
            number += 1
        _add_slide_markdown(
            markdown,
            number,
            f"{unit_id}｜体験",
            "実習コード" if unit.code_lines else "実習",
            [f"体験：{unit.fields['体験']}", f"ヒント：{unit.fields['ヒント']}", f"再試行：{unit.fields['再試行']}"],
            _notes(unit, "体験を実施し、必要に応じてヒントを提示する。"),
            unit,
        )
        number += 1
        _add_slide_markdown(
            markdown,
            number,
            f"{unit_id}｜確認",
            "質疑応答",
            [f"確認：{unit.fields['確認']}"],
            _notes(unit, "体験結果を確認し、受講者に説明してもらう。"),
        )
        number += 1
        _add_slide_markdown(
            markdown,
            number,
            f"{unit_id}｜次の用語へ",
            "まとめ",
            [f"接続：{unit.fields['接続']}"],
            _notes(unit, "今回の学びを整理し、次の用語が必要になる理由を説明する。"),
        )
        number += 1
    return parse_markdown("\n".join(markdown))


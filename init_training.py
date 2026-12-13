"""Create a non-destructive archive folder for one training course."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re


ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def initialize_training(root: Path, training_id: str) -> Path:
    """Create output/<training_id> and its input/output subfolders.

    Existing files are preserved. Missing README and template files are created,
    so this function can safely be called when resuming a training project.
    """
    if not ID_PATTERN.fullmatch(training_id):
        raise ValueError("研修IDは英数字で始め、英数字・ハイフン・アンダースコアを使用してください")
    project = root / "output" / training_id
    input_dir = project / "input"
    output_dir = project / "output"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_if_missing(
        project / "配布版一覧.json",
        json.dumps({"schema": 1, "latest": None, "releases": []}, ensure_ascii=False, indent=2) + "\n",
    )

    _write_if_missing(
        input_dir / "README.md",
        """# 入力資料\n\nここに研修仕様、構成、受講者から提供された資料、実習用データ、チャット記録を保存します。\n生成された教材はこのフォルダへ保存しません。\n""",
    )
    _write_if_missing(
        input_dir / "チャット記録.md",
        """# チャット記録\n\nこの研修を作成するための利用者とエージェントの確認記録を追記します。\n未確認事項、仮定、承認、変更を省略せずに記録してください。\n\n## 会話\n\n""",
    )
    template = root / "templates" / "研修仕様_template.md"
    if template.exists():
        _write_if_missing(input_dir / "研修仕様.md", template.read_text(encoding="utf-8"))
    _write_if_missing(
        output_dir / "README.md",
        """# 生成資料\n\nここにPowerPoint、講師ノート、受講者資料、演習、解答例、ZIPなどの生成物を保存します。\n入力資料やチャット記録は隣の `input/` にあります。\n""",
    )
    return project


def _write_if_missing(path: Path, content: str) -> None:
    if not path.exists():
        path.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="研修ごとのinput/outputフォルダを作成")
    parser.add_argument("--id", required=True, dest="training_id", help="研修ID（例: python-csv-basic）")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="リポジトリのルート（既定: カレントフォルダ）")
    args = parser.parse_args()
    try:
        project = initialize_training(args.root.resolve(), args.training_id)
    except (OSError, ValueError) as error:
        parser.exit(1, f"研修フォルダを作成できませんでした: {error}\n")
    print(f"研修フォルダを準備しました: {project}")
    print(f"入力: {project / 'input'}")
    print(f"出力: {project / 'output'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

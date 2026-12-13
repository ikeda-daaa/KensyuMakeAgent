"""Register and verify existing distribution files without moving course materials."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile

from init_training import ID_PATTERN


INDEX_NAME = "配布版一覧.json"
EMPTY_INDEX = {"schema": 1, "latest": None, "releases": []}


def course_path(root: Path, training_id: str) -> Path:
    if not ID_PATTERN.fullmatch(training_id):
        raise ValueError("研修IDに使用できない文字があります")
    parent = (root / "output").resolve()
    project = (parent / training_id).resolve()
    if project.parent != parent:
        raise ValueError("研修フォルダが保存先の外を参照しています")
    return project


def read_index(project: Path) -> dict:
    path = project / INDEX_NAME
    if not path.exists():
        return json.loads(json.dumps(EMPTY_INDEX))
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("releases"), list):
        raise ValueError(f"索引の形式が不正です: {path}")
    for entry in data["releases"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("version"), str) or not isinstance(entry.get("status"), str) or not entry["status"].strip() or not isinstance(entry.get("files"), list):
            raise ValueError(f"配布版の記録が不正です: {path}")
        records = entry["files"]
        for record in records:
            if (not isinstance(record, dict) or record.get("role") not in {"learner", "instructor", "quality", "slides"}
                    or not isinstance(record.get("path"), str) or not isinstance(record.get("bytes"), int)
                    or record["bytes"] < 0 or not isinstance(record.get("sha256"), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"])):
                raise ValueError(f"ファイルの記録が不正です: {path}")
        if any(sum(r["role"] == role for r in records) != 1 for role in ("learner", "instructor", "quality")):
            raise ValueError(f"配布版の必須ファイル記録が不足・重複しています: {path}")
        if len({r["path"] for r in records}) != len(records):
            raise ValueError(f"配布版のファイル記録が重複しています: {path}")
    versions = [entry["version"] for entry in data["releases"]]
    if len(set(versions)) != len(versions) or data.get("latest") not in [None, *versions]:
        raise ValueError(f"索引の版指定が不正です: {path}")
    return data


def resolve_file(project: Path, relative: str) -> Path:
    supplied = Path(relative)
    if supplied.is_absolute() or ".." in supplied.parts:
        raise ValueError("ファイルは研修フォルダからの相対パスで指定してください")
    path = (project / supplied).resolve()
    output_dir = (project / "output").resolve()
    if not output_dir.is_relative_to(project.resolve()) or not path.is_relative_to(output_dir):
        raise ValueError("配布対象は対象研修の output/ 内に置いてください")
    if not path.is_file():
        raise ValueError(f"ファイル欠落: {relative}")
    return path


def file_record(project: Path, relative: str, role: str) -> dict:
    path = resolve_file(project, relative)
    if role in {"learner", "instructor"}:
        if path.suffix.lower() != ".zip":
            raise ValueError(f"{role} はZIPを指定してください")
        with zipfile.ZipFile(path) as archive:
            if not archive.namelist() or archive.testzip() is not None:
                raise ValueError(f"ZIPが空か破損しています: {relative}")
    if role == "slides" and path.suffix.lower() != ".pptx":
        raise ValueError("slides はPowerPointを指定してください")
    return {"role": role, "path": path.relative_to(project.resolve()).as_posix(),
            "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def register(root: Path, training_id: str, version: str, files: list[tuple[str, str]],
             status: str, *, latest: bool = False) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", version):
        raise ValueError("版番号に使用できない文字があります")
    if not status.strip():
        raise ValueError("検証状態を明記してください")
    project = course_path(root, training_id)
    data = read_index(project)
    if any(entry["version"] == version for entry in data["releases"]):
        raise ValueError(f"登録済みの版は変更しません: {version}")
    roles = [role for role, _ in files]
    if any(roles.count(role) != 1 for role in ("learner", "instructor", "quality")):
        raise ValueError("受講者ZIP・講師ZIP・品質チェックを各1点指定してください")
    if any(role not in {"learner", "instructor", "quality", "slides"} for role in roles):
        raise ValueError("不明なファイル種別です")
    records = [file_record(project, path, role) for role, path in files]
    if len({record["path"] for record in records}) != len(records):
        raise ValueError("同じファイルを複数の用途に登録できません")
    entry = {"version": version, "status": status.strip(),
             "registered_at": datetime.now(timezone.utc).isoformat(), "files": records}
    data["releases"].append(entry)
    if latest:
        data["latest"] = version
    # All input validation happens before writing metadata. Deliverables stay untouched.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=project,
                                         prefix=".releases-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, project / INDEX_NAME)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return entry


def verify(project: Path, entry: dict) -> list[str]:
    errors = []
    for record in entry["files"]:
        try:
            path = resolve_file(project, record["path"])
            if path.stat().st_size != record["bytes"] or hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
                errors.append(f"登録後に変更: {record['path']}")
        except (OSError, ValueError) as error:
            errors.append(str(error))
    return errors


def show(root: Path, training_id: str | None = None) -> bool:
    if training_id:
        projects = [course_path(root, training_id)]
        legacy = [root / "workspace" / training_id]
    else:
        output = root / "output"
        projects = sorted(p for p in output.iterdir() if p.is_dir() and not p.name.startswith("_")) if output.exists() else []
        old = root / "workspace"
        legacy = sorted(p for p in old.iterdir() if p.is_dir() and not p.name.startswith("_")) if old.exists() else []
    ok = True
    found = False
    for project in projects:
        if not project.exists():
            continue
        found = True
        data = read_index(project)
        print(f"{project.name}: 採用配布版={data['latest'] or '未選定'}")
        if not data["releases"]:
            print("  配布版の登録なし（既存ファイルの配布可否は未確認）")
        for entry in data["releases"]:
            errors = verify(project, entry)
            ok = ok and not errors
            print(f"  {entry['version']}: {entry['status']} / {'要修正' if errors else '登録ファイル一致'}")
            for record in entry["files"]:
                print(f"    {record['role']}: {record['path']}")
            for error in errors:
                print(f"    ! {error}")
    for project in legacy:
        if project.is_dir():
            found = True
            print(f"{project.name}: 旧形式 workspace/ に保管・配布版未登録。配布状況.mdと現物を確認")
    if not found:
        raise ValueError("対象の研修がありません")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="配布版の登録・所在・SHA-256を確認")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--id")
    adding = commands.add_parser("register")
    adding.add_argument("--id", required=True)
    adding.add_argument("--version", required=True)
    adding.add_argument("--learner", required=True, help="研修フォルダからの相対パス")
    adding.add_argument("--instructor", required=True)
    adding.add_argument("--quality", required=True)
    adding.add_argument("--slides", action="append", default=[])
    adding.add_argument("--status", required=True, help="確認済みの範囲と未確認事項")
    adding.add_argument("--latest", action="store_true", help="この版を採用配布版に指定")
    args = parser.parse_args()
    try:
        if args.command == "list":
            return 0 if show(args.root.resolve(), args.id) else 1
        files = [(role, getattr(args, role)) for role in ("learner", "instructor", "quality")]
        files.extend(("slides", path) for path in args.slides)
        register(args.root.resolve(), args.id, args.version, files, args.status, latest=args.latest)
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        parser.exit(1, f"配布版を確認できませんでした: {error}\n")
    print(f"配布版を登録しました: {args.id} / {args.version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Merge RixEngine Ads keys into an app Info.plist without overwriting user values.

Defaults are dry-run; pass --write to save (a timestamped backup is created).

Usage:
  python3 merge_info_plist.py --plist App/Info.plist
  python3 merge_info_plist.py --plist App/Info.plist --write
  python3 merge_info_plist.py --plist App/Info.plist --host https://ads.example.com/rtb --write
"""

from __future__ import annotations

import argparse
import plistlib
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_FRAGMENT = Path(__file__).resolve().parent.parent / "assets" / "Info.plist.fragment.plist"


def _merge_dict(dst: dict[str, Any], src: dict[str, Any], force: bool, path: str = "") -> tuple[int, int]:
    added = 0
    kept = 0
    for key, value in src.items():
        current_path = f"{path}.{key}" if path else key
        if key not in dst:
            dst[key] = value
            added += 1
            print(f"+ {current_path}")
        elif isinstance(dst[key], dict) and isinstance(value, dict):
            a, k = _merge_dict(dst[key], value, force, current_path)
            added += a
            kept += k
        elif isinstance(dst[key], list) and isinstance(value, list):
            existing = dst[key]
            existing_skad = {
                item.get("SKAdNetworkIdentifier")
                for item in existing
                if isinstance(item, dict) and item.get("SKAdNetworkIdentifier")
            }
            for item in value:
                if (
                    key == "SKAdNetworkItems"
                    and isinstance(item, dict)
                    and item.get("SKAdNetworkIdentifier") in existing_skad
                ):
                    continue
                if item not in existing:
                    existing.append(item)
                    added += 1
            print(f"~ {current_path}: merged array ({len(existing)} items)")
        else:
            if force:
                dst[key] = value
                added += 1
                print(f"~ {current_path}: overwritten")
            else:
                kept += 1
                print(f"= {current_path}: kept existing value")
    return added, kept


def _load(path: Path) -> tuple[dict[str, Any], bool]:
    raw = path.read_bytes()
    is_binary = raw.startswith(b"bplist00")
    with path.open("rb") as f:
        return plistlib.load(f), is_binary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plist", required=True, help="目标 Info.plist")
    parser.add_argument("--fragment", default=str(DEFAULT_FRAGMENT), help="片段 plist（默认 skill 内置）")
    parser.add_argument("--att-description", help="设置 NSUserTrackingUsageDescription")
    parser.add_argument("--host", help="设置 RixEngineHost")
    parser.add_argument("--gad-app-id", help="设置 GADApplicationIdentifier")
    parser.add_argument("--skip-skad", action="store_true", help="不合并 SKAdNetworkItems")
    parser.add_argument("--skip-queries", action="store_true", help="不合并 LSApplicationQueriesSchemes")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的标量值")
    parser.add_argument("--create", action="store_true", help="Info.plist 不存在时新建（适用于 Xcode 16 GENERATE_INFOPLIST_FILE=YES）")
    parser.add_argument("--write", action="store_true", help="写入文件（默认只预览）")
    args = parser.parse_args()

    plist_path = Path(args.plist).expanduser().resolve()
    fragment_path = Path(args.fragment).expanduser().resolve()
    if not fragment_path.is_file():
        print(f"error: 找不到片段: {fragment_path}", file=sys.stderr)
        return 2

    existed = plist_path.is_file()
    if not existed and not args.create:
        print(f"error: 找不到 Info.plist: {plist_path}（若是 Xcode 16 GENERATE_INFOPLIST_FILE=YES 工程，可加 --create 新建）", file=sys.stderr)
        return 2

    try:
        if existed:
            target, was_binary = _load(plist_path)
        else:
            target, was_binary = {}, False
        with fragment_path.open("rb") as f:
            fragment = plistlib.load(f)
    except Exception as exc:  # noqa: BLE001
        print(f"error: 解析 plist 失败: {exc}", file=sys.stderr)
        return 2

    # Treat empty scalar values as missing so the template can fill them.
    for key in ("NSUserTrackingUsageDescription", "RixEngineHost", "GADApplicationIdentifier"):
        if key in target and not str(target.get(key) or "").strip():
            target.pop(key, None)

    if args.skip_skad:
        fragment.pop("SKAdNetworkItems", None)
    if args.skip_queries:
        fragment.pop("LSApplicationQueriesSchemes", None)

    print(f"target:   {plist_path}")
    print(f"fragment: {fragment_path}")
    added, kept = _merge_dict(target, fragment, args.force)

    if args.att_description:
        target["NSUserTrackingUsageDescription"] = args.att_description
        print("~ NSUserTrackingUsageDescription")
    if args.host:
        target["RixEngineHost"] = args.host
        print("~ RixEngineHost")
    if args.gad_app_id:
        target["GADApplicationIdentifier"] = args.gad_app_id
        print("~ GADApplicationIdentifier")

    print(f"summary: {added} added/changed, {kept} kept")
    if added == 0 and not any([args.att_description, args.host, args.gad_app_id]):
        print("no changes")
        return 0
    if not args.write:
        print("dry-run: 未写入（加 --write 保存）")
        return 0

    if existed:
        backup = plist_path.with_name(
            f"{plist_path.name}.bak-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        )
        shutil.copy2(plist_path, backup)
        print(f"backup: {backup}")
    else:
        plist_path.parent.mkdir(parents=True, exist_ok=True)
    fmt = plistlib.FMT_BINARY if was_binary else plistlib.FMT_XML
    with plist_path.open("wb") as f:
        plistlib.dump(target, f, fmt=fmt, sort_keys=False)
    print("saved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

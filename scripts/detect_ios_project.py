#!/usr/bin/env python3
"""Inspect an iOS host app before integrating RixEngine Ads.

Usage:
  python3 detect_ios_project.py --root /path/to/host
  python3 detect_ios_project.py --root . --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _probe import next_steps, probe, recommended_method


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="宿主工程根目录（默认当前目录）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.exists():
        print(f"error: 路径不存在: {root}", file=sys.stderr)
        return 2

    p = probe(root)
    if args.json:
        data = p.to_dict()
        data["next_steps"] = next_steps(p)
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    print("# RixEngine Ads 集成侦察")
    print()
    print(f"- 根目录: `{p.root}`")
    print(f"- Xcode 工程: {', '.join(f'`{x.name}`' for x in p.projects) or '未找到'}")
    print(f"- Workspace: {', '.join(f'`{x.name}`' for x in p.workspaces) or '未找到'}")
    print(f"- Podfile: {f'`{p.podfile}`' if p.podfile else '无'}")
    print(f"- Package.swift: {f'`{p.package_swift}`' if p.package_swift else '无'}")
    print()

    print("## Targets")
    if p.targets:
        for t in p.targets:
            app = " (App)" if "application" in t.product_type else ""
            print(f"- `{t.name}`{app} `{t.product_type or 'unknown'}`")
    else:
        print("- 未解析到 PBXNativeTarget")
    print()

    print("## 部署目标")
    print(f"- {', '.join(p.deployment_targets) or '未找到 IPHONEOS_DEPLOYMENT_TARGET'}")
    print()

    print("## 现有集成")
    if p.integrations:
        for item in p.integrations:
            print(f"- {item}")
        if len(p.integrations) > 1:
            print("- **重复集成风险：只能保留一种。**")
    else:
        print("- 未检测到 AlxAds/RixEngineAds 依赖")
    print()

    print("## Info.plist")
    pl = p.plist
    print(f"- 文件: `{pl.path}`" if pl.path else "- 文件: 未找到（可能使用 GENERATE_INFOPLIST_FILE）")
    print(f"- NSUserTrackingUsageDescription: {'有' if pl.att_description else '无'}")
    print(f"- SKAdNetworkItems: {pl.skad_count} 条")
    print(f"- LSApplicationQueriesSchemes: {pl.query_schemes_count} 条")
    print(f"- RixEngineHost: {pl.rixengine_host or '未配置'}")
    print(f"- GADApplicationIdentifier: {'有' if pl.gad_app_id else '无'}")
    print()

    print("## 源码")
    src = p.source
    print(f"- import AlxAds: {'是' if src.has_import else '否'}")
    print(f"- 初始化调用: {'是' if src.has_initialize else '否'}")
    print(f"- setHost 在 DEBUG 外: {'是（警告）' if src.set_host_outside_debug else '否/未使用'}")
    print(f"- setDebug 在 DEBUG 外: {'是（警告）' if src.set_debug_outside_debug else '否/未使用'}")
    print(f"- 旧竞价 API: {'有（建议迁移）' if src.deprecated_bidding else '无'}")
    print(f"- 占位符: {', '.join(src.placeholders) if src.placeholders else '无'}")
    print()

    print("## 聚合适配器")
    if p.adapters:
        for platform, files in sorted(p.adapters.items()):
            print(f"- {platform}: {', '.join(files)}")
    else:
        print("- 未检测到适配器源码引用")
    print()

    if p.issues:
        print("## 问题")
        for issue in p.issues:
            print(f"- {issue}")
        print()

    print("## 建议")
    print(f"- 集成方式: **{recommended_method(p)}**")
    for step in next_steps(p):
        print(f"- {step}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

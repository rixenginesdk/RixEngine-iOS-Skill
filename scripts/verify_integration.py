#!/usr/bin/env python3
"""Static acceptance checks for a RixEngine Ads host-app integration.

Usage:
  python3 verify_integration.py --root /path/to/host
  python3 verify_integration.py --root . --expect spm --strict --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _probe import probe

LEVELS = {"error": 0, "warning": 1, "info": 2}


@dataclass
class Check:
    level: str
    code: str
    message: str
    fix: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "fix": self.fix,
        }


def _has_objc_flag(p) -> bool:
    for text in p.pbxproj_texts.values():
        for m in re.finditer(r"OTHER_LDFLAGS\s*=\s*\((.*?)\);", text, re.S):
            if "-ObjC" in m.group(1):
                return True
        if re.search(r'OTHER_LDFLAGS\s*=\s*"?[^";]*-ObjC', text):
            return True
    return False


def _demo_host(host: str | None) -> bool:
    if not host:
        return False
    return "demo." in host or "demo-" in host


def run_checks(p, expect: str | None) -> list[Check]:
    checks: list[Check] = []

    def add(level: str, code: str, message: str, fix: str = "") -> None:
        checks.append(Check(level, code, message, fix))

    if not p.projects and not p.package_swift:
        add("error", "NO_PROJECT", "未找到 .xcodeproj 或 Package.swift。", "确认 --root 指向 iOS 宿主工程根目录。")
        return checks

    # Integration method
    if len(p.integrations) == 0:
        add(
            "error",
            "NO_DEPENDENCY",
            "未检测到 RixEngineAds 依赖（CocoaPods/SPM/手动）。",
            "按 references/integration-methods.md 选择一种方式集成。",
        )
    elif len(p.integrations) > 1:
        add(
            "error",
            "MULTIPLE_INTEGRATIONS",
            "检测到多种集成方式：" + " / ".join(p.integrations) + "。",
            "只保留一种；删除其余 framework 引用/依赖后重新构建。",
        )
    if expect and p.integrations and expect not in p.integrations:
        add(
            "error",
            "UNEXPECTED_METHOD",
            f"预期 {expect}，实际检测到 {' / '.join(p.integrations)}。",
            "按预期方式重新集成，或去掉 --expect。",
        )

    # Deployment target
    for version in p.deployment_targets:
        try:
            if float(version.split(".")[0]) < 15:
                add(
                    "error",
                    "DEPLOYMENT_TARGET",
                    f"Deployment Target {version} < 15.0。",
                    "把 App/Extension target 的 iOS Deployment Target 调到 15.0+。",
                )
                break
        except (ValueError, IndexError):
            continue

    # Source usage
    if p.integrations:
        if not p.source.has_import:
            add(
                "error" if not p.adapters else "warning",
                "NO_IMPORT",
                "未找到 import AlxAds 或 #import <AlxAds/...>。",
                "Swift: import AlxAds；ObjC: #import <AlxAds/AlxAds-Swift.h>。",
            )
        if not p.source.has_initialize:
            if p.adapters:
                add(
                    "warning",
                    "NO_DIRECT_INIT",
                    "宿主未直接初始化 SDK（可能由聚合适配器初始化）。",
                    "确认 adapter 的 appid/sid/token 与宿主/后台一致。",
                )
            else:
                add(
                    "error",
                    "NO_INIT",
                    "未找到 AlxSdk.initializeSDK / initializeSDKWithToken 调用。",
                    "按 references/sdk-api.md 在主线程初始化。",
                )

    # Info.plist / privacy
    pl = p.plist
    if not pl.att_description:
        add(
            "warning",
            "NO_ATT_DESCRIPTION",
            "Info.plist 缺少 NSUserTrackingUsageDescription。",
            "如果 App 请求 ATT，必须添加用户可读用途说明。",
        )
    if pl.skad_count == 0:
        add(
            "warning",
            "NO_SKADNETWORK",
            "Info.plist 未发现 SKAdNetworkItems。",
            "用 assets/Info.plist.fragment.plist 合并归因列表。",
        )
    if _demo_host(pl.rixengine_host):
        add(
            "warning",
            "DEMO_HOST",
            f"RixEngineHost 看起来是 Demo/测试地址：{pl.rixengine_host}",
            "生产包改为正式 host，或仅在 Debug 使用 setHost。",
        )

    # Debug-only configuration
    if p.source.set_host_outside_debug:
        add(
            "warning",
            "SETHOST_OUTSIDE_DEBUG",
            "AlxSdk.setHost 出现在 #if DEBUG 之外。",
            "如果这是测试/私有化 host，移入 #if DEBUG；生产 host 请确认是有意配置。",
        )
    if p.source.set_debug_outside_debug:
        add(
            "warning",
            "SETDEBUG_OUTSIDE_DEBUG",
            "AlxSdk.setDebug 出现在 #if DEBUG 之外。",
            "把 setDebug(true) 移入 #if DEBUG。",
        )

    # Deprecated bidding API
    if p.source.deprecated_bidding:
        add(
            "warning",
            "DEPRECATED_BIDDING",
            "代码仍在使用 reportBiddingUrl() / reportChargingUrl()。",
            "迁移到 reportBiddingWin(extra:) / reportBiddingImpression(extra:)。",
        )

    # Placeholders
    if p.source.placeholders:
        add(
            "warning",
            "PLACEHOLDERS",
            "仍存在占位符：" + ", ".join(p.source.placeholders[:8]),
            "替换为真实 token/sid/appId/广告位后再发布。",
        )

    # -ObjC for ObjC / adapters
    if p.adapters or any(path.endswith((".m", ".mm")) for path in p.source.sample_files):
        if not _has_objc_flag(p):
            add(
                "warning",
                "NO_OBJC_FLAG",
                "ObjC/混编工程或适配器存在，但 OTHER_LDFLAGS 未检测到 -ObjC。",
                "在 Build Settings → Other Linker Flags 加 $(inherited) -ObjC。",
            )

    # Adapter language conflict
    for platform, files in p.adapters.items():
        has_swift = any(f.endswith(".swift") for f in files)
        has_objc = any(f.endswith(".m") for f in files)
        if has_swift and has_objc:
            add(
                "error",
                "ADAPTER_LANGUAGE_CONFLICT",
                f"{platform} 同时引入了 Swift 与 ObjC 适配器：{', '.join(files[:6])}。",
                "同一平台只保留一种语言适配器。",
            )

    # AdMob app id
    admob_files = p.adapters.get("admob", [])
    if admob_files and not pl.gad_app_id:
        add(
            "warning",
            "NO_GAD_APP_ID",
            "引入了 AdMob 适配器，但 Info.plist 未发现 GADApplicationIdentifier。",
            "接入 Google Mobile Ads 时必须配置 GADApplicationIdentifier。",
        )

    if not checks:
        add("info", "OK", "静态检查通过。")
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="宿主工程根目录")
    parser.add_argument("--expect", choices=["cocoapods", "spm", "manual"], help="预期集成方式")
    parser.add_argument("--strict", action="store_true", help="warning 也视为失败")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.exists():
        print(f"error: 路径不存在: {root}", file=sys.stderr)
        return 2

    p = probe(root)
    checks = run_checks(p, args.expect)
    errors = [c for c in checks if c.level == "error"]
    warnings = [c for c in checks if c.level == "warning"]
    infos = [c for c in checks if c.level == "info"]

    exit_code = 0
    if errors or (args.strict and warnings):
        exit_code = 1

    if args.json:
        print(
            json.dumps(
                {
                    "root": str(root),
                    "integrations": p.integrations,
                    "checks": [c.to_dict() for c in checks],
                    "summary": {
                        "errors": len(errors),
                        "warnings": len(warnings),
                        "info": len(infos),
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return exit_code

    print(f"# RixEngine Ads 静态验收\n")
    print(f"- 根目录: `{root}`")
    print(f"- 集成方式: {', '.join(p.integrations) or '未检测到'}")
    print()

    for level in ("error", "warning", "info"):
        group = [c for c in checks if c.level == level]
        if not group:
            continue
        header = {"error": "## Error", "warning": "## Warning", "info": "## Info"}[level]
        print(header)
        for c in group:
            print(f"- [{c.code}] {c.message}")
            if c.fix:
                print(f"  - 修复: {c.fix}")
        print()

    print(f"结果: {len(errors)} error / {len(warnings)} warning / {len(infos)} info")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

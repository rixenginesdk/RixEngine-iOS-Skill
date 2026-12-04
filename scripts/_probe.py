#!/usr/bin/env python3
"""Shared project probing helpers for the RixEngine Ads iOS integration skill.

No third-party dependencies; safe to run on a host app checkout.
"""

from __future__ import annotations

import os
import plistlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

EXCLUDED_DIRS = {
    ".git",
    ".build",
    ".swiftpm",
    "Pods",
    "Carthage",
    "DerivedData",
    "build",
    "SourcePackages",
    "node_modules",
    ".dart_tool",
    "Flutter",
    ".agents",
    ".claude",
    ".dsh",
    ".cursor",
}

PBX_DEPLOYMENT_RE = re.compile(r"IPHONEOS_DEPLOYMENT_TARGET\s*=\s*([0-9.]+)\s*;")
PBX_INFOPLIST_RE = re.compile(r"INFOPLIST_FILE\s*=\s*\"?([^;\"]+)\"?\s*;")
ADAPTER_NAME_RE = re.compile(
    r"\b(AlxAdmob[A-Za-z0-9_]+|AlxMaxMediationAdapter|AlxTopOn[A-Za-z0-9_]+|ISAlxCustom[A-Za-z0-9_]+)\.(swift|m)\b"
)

PLACEHOLDER_RE = re.compile(r"\bYOUR_[A-Z0-9_]+\b")
DEPRECATED_BIDDING_RE = re.compile(r"\breportBiddingUrl\b|\breportChargingUrl\b")


def read_text(path: Path, limit: int = 2_000_000) -> str:
    try:
        if path.stat().st_size > limit:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def iter_files(root: Path, suffixes: Iterable[str] | None = None) -> Iterable[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames
            if d not in EXCLUDED_DIRS
            and not d.endswith(".xcodeproj")
            and not d.endswith(".xcframework")
            and not d.endswith(".framework")
            and not d.endswith(".bundle")
            and not d.endswith(".app")
        ]
        for name in filenames:
            p = Path(dirpath) / name
            if suffixes is not None and p.suffix.lower() not in suffixes:
                continue
            yield p


def find_projects(root: Path, max_depth: int = 4) -> list[Path]:
    found: list[Path] = []
    root = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        if len(rel.parts) > max_depth:
            dirnames[:] = []
            continue
        keep: list[str] = []
        for d in dirnames:
            if d in EXCLUDED_DIRS:
                continue
            if d.endswith(".xcodeproj") or d.endswith(".xcworkspace"):
                found.append(Path(dirpath) / d)
                continue
            keep.append(d)
        dirnames[:] = keep
        for name in filenames:
            if name.endswith(".xcodeproj") or name.endswith(".xcworkspace"):
                found.append(Path(dirpath) / name)
    return sorted(set(found))


@dataclass
class TargetInfo:
    name: str
    product_type: str = ""
    uuid: str = ""


@dataclass
class PlistInfo:
    path: str | None = None
    att_description: str | None = None
    skad_count: int = 0
    query_schemes_count: int = 0
    rixengine_host: str | None = None
    gad_app_id: str | None = None
    parsed: bool = False


@dataclass
class SourceInfo:
    has_import: bool = False
    has_initialize: bool = False
    has_set_host: bool = False
    has_set_debug: bool = False
    set_host_outside_debug: bool = False
    set_debug_outside_debug: bool = False
    deprecated_bidding: bool = False
    placeholders: list[str] = field(default_factory=list)
    sample_files: list[str] = field(default_factory=list)


@dataclass
class Probe:
    root: Path
    projects: list[Path]
    workspaces: list[Path]
    podfile: Path | None
    package_swift: Path | None
    pbxproj_texts: dict[str, str]
    targets: list[TargetInfo]
    deployment_targets: list[str]
    integrations: list[str]
    adapters: dict[str, list[str]]
    plist: PlistInfo
    source: SourceInfo
    issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": str(self.root),
            "projects": [str(p) for p in self.projects],
            "workspaces": [str(p) for p in self.workspaces],
            "podfile": str(self.podfile) if self.podfile else None,
            "package_swift": str(self.package_swift) if self.package_swift else None,
            "targets": [t.__dict__ for t in self.targets],
            "deployment_targets": self.deployment_targets,
            "integrations": self.integrations,
            "adapters": self.adapters,
            "plist": self.plist.__dict__,
            "source": self.source.__dict__,
            "issues": self.issues,
            "recommended": recommended_method(self),
        }


def _target_names(text: str) -> list[TargetInfo]:
    out: list[TargetInfo] = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if "isa = PBXNativeTarget;" not in line:
            continue
        name = ""
        uuid = ""
        # Previous non-empty line: <UUID> /* <name> */ = {
        for j in range(i - 1, max(-1, i - 4), -1):
            m = re.match(r"\s*([0-9A-Fa-f]{24})\s*/\*\s*(.*?)\s*\*/", lines[j])
            if m:
                uuid, name = m.group(1), m.group(2).strip()
                break
        if not name:
            continue
        product_type = ""
        for j in range(i + 1, min(len(lines), i + 80)):
            if lines[j].strip() == "};":
                break
            m = re.search(r"productType\s*=\s*\"([^\"]+)\"", lines[j])
            if m:
                product_type = m.group(1)
        out.append(TargetInfo(name=name, product_type=product_type, uuid=uuid))
    return out


def _deployment_targets(text: str) -> list[str]:
    return sorted({m.group(1) for m in PBX_DEPLOYMENT_RE.finditer(text)})


def _has_min_ios(version: str, minimum: float = 15.0) -> bool:
    try:
        return float(version.split(".")[0]) >= minimum
    except (ValueError, IndexError):
        return False


def _first_existing_plist(root: Path, pbx_text: str) -> Path | None:
    candidates: list[Path] = []
    for m in PBX_INFOPLIST_RE.finditer(pbx_text):
        raw = m.group(1).strip().strip('"')
        raw = raw.replace("$(SRCROOT)", str(root)).replace("${SRCROOT}", str(root))
        raw = raw.replace("$(PROJECT_DIR)", str(root)).replace("${PROJECT_DIR}", str(root))
        p = Path(raw)
        if not p.is_absolute():
            p = root / p
        if p.exists():
            candidates.append(p)
    if candidates:
        return candidates[0]
    # Fallback: any Info.plist under root (excluding Pods) - prefer shallow.
    plists = [p for p in iter_files(root, {".plist"}) if p.name == "Info.plist"]
    plists.sort(key=lambda p: (len(p.parts), str(p)))
    return plists[0] if plists else None


def _plist_info(root: Path, pbx_text: str) -> PlistInfo:
    info = PlistInfo()
    p = _first_existing_plist(root, pbx_text)
    if p:
        info.path = str(p)
        try:
            with p.open("rb") as f:
                d = plistlib.load(f)
            info.parsed = True
            info.att_description = d.get("NSUserTrackingUsageDescription")
            skad = d.get("SKAdNetworkItems") or []
            if isinstance(skad, list):
                info.skad_count = len(skad)
            schemes = d.get("LSApplicationQueriesSchemes") or []
            if isinstance(schemes, list):
                info.query_schemes_count = len(schemes)
            info.rixengine_host = d.get("RixEngineHost")
            info.gad_app_id = d.get("GADApplicationIdentifier")
        except Exception:
            pass

    # Generated Info.plist settings (INFOPLIST_KEY_*).
    att_key = re.search(
        r"INFOPLIST_KEY_NSUserTrackingUsageDescription\s*=\s*\"?([^;\"\n]+)\"?;",
        pbx_text,
    )
    if att_key and not info.att_description:
        info.att_description = att_key.group(1).strip()
    host_key = re.search(r"INFOPLIST_KEY_RixEngineHost\s*=\s*\"?([^;\"\n]+)\"?;", pbx_text)
    if host_key and not info.rixengine_host:
        info.rixengine_host = host_key.group(1).strip()
    gad_key = re.search(r"INFOPLIST_KEY_GADApplicationIdentifier\s*=\s*\"?([^;\"\n]+)\"?;", pbx_text)
    if gad_key and not info.gad_app_id:
        info.gad_app_id = gad_key.group(1).strip()
    return info


def _source_info(files: list[Path], package_swift_text: str) -> SourceInfo:
    info = SourceInfo()
    placeholders: set[str] = set()
    for p in files:
        if p.suffix.lower() not in {".swift", ".m", ".mm", ".h"}:
            continue
        text = read_text(p)
        if not text:
            continue
        placeholders.update(PLACEHOLDER_RE.findall(text))
        if re.search(r"^\s*import\s+AlxAds\b", text, re.M) or "<AlxAds/" in text:
            info.has_import = True
            info.sample_files.append(str(p))
        if re.search(r"AlxSdk\.initializeSDK\s*\(|initializeSDKWithToken\s*:", text):
            info.has_initialize = True
            info.sample_files.append(str(p))
        if re.search(r"AlxSdk\.setHost\s*\(|setHostWithHostUrl\s*:", text):
            info.has_set_host = True
            if not _inside_debug(text, re.compile(r"AlxSdk\.setHost\s*\(|setHostWithHostUrl\s*:")):
                info.set_host_outside_debug = True
        if re.search(r"AlxSdk\.setDebug\s*\(|\[\s*AlxSdk\s+setDebug\s*:", text):
            info.has_set_debug = True
            if not _inside_debug(text, re.compile(r"AlxSdk\.setDebug\s*\(|\[\s*AlxSdk\s+setDebug\s*:")):
                info.set_debug_outside_debug = True
        if DEPRECATED_BIDDING_RE.search(text):
            info.deprecated_bidding = True

    if package_swift_text:
        placeholders.update(PLACEHOLDER_RE.findall(package_swift_text))
    info.placeholders = sorted(placeholders)
    info.sample_files = sorted(set(info.sample_files))[:20]
    return info


def _inside_debug(text: str, pattern: re.Pattern[str]) -> bool:
    """Rough #if DEBUG stack tracking; returns True if every match is inside DEBUG."""
    if not pattern.search(text):
        return False
    stack: list[bool] = []
    found_outside = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#if"):
            stack.append("DEBUG" in stripped)
        elif stripped.startswith("#elseif"):
            if stack:
                stack[-1] = "DEBUG" in stripped or stack[-1]
        elif stripped.startswith("#endif"):
            if stack:
                stack.pop()
        elif pattern.search(line):
            if not any(stack):
                found_outside = True
                break
    return not found_outside


def _integrations(
    root: Path,
    podfile: Path | None,
    package_text: str,
    pbx_texts: dict[str, str],
    project_names: list[str],
) -> list[str]:
    out: list[str] = []
    if podfile and "RixEngineAds" in read_text(podfile):
        local_podfile = podfile.parent == root
        pod_text = read_text(podfile)
        mentions_project = any(
            re.search(
                rf"(?:target|project)\s+['\"][^'\"]*{re.escape(name)}[^'\"]*['\"]",
                pod_text,
            )
            for name in project_names
            if name
        )
        if local_podfile or mentions_project:
            out.append("cocoapods")
    for text in pbx_texts.values():
        if "productName = RixEngineAds" in text or "RixEngine-iOS-SDK.git" in text:
            out.append("spm")
            break
    if "RixEngine-iOS-SDK.git" in package_text or "rixengine-ios-sdk" in package_text.lower():
        out.append("spm")
    for text in pbx_texts.values():
        if "AlxAds.xcframework" in text:
            out.append("manual")
            break
    # Deduplicate preserving order.
    seen: set[str] = set()
    uniq: list[str] = []
    for item in out:
        if item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq


def _adapters(pbx_texts: dict[str, str]) -> dict[str, list[str]]:
    platforms: dict[str, list[str]] = {}
    for text in pbx_texts.values():
        for m in ADAPTER_NAME_RE.finditer(text):
            name, ext = m.group(1), m.group(2)
            if name.startswith("AlxAdmob"):
                key = "admob"
            elif name.startswith("AlxMax"):
                key = "max"
            elif name.startswith("AlxTopOn"):
                key = "topon"
            else:
                key = "levelplay"
            platforms.setdefault(key, [])
            entry = f"{name}.{ext}"
            if entry not in platforms[key]:
                platforms[key].append(entry)
    return platforms


def probe(root: Path) -> Probe:
    root = root.resolve()
    projects = [p for p in find_projects(root) if p.suffix == ".xcodeproj"]
    workspaces = [p for p in find_projects(root) if p.suffix == ".xcworkspace"]
    podfile = root / "Podfile" if (root / "Podfile").exists() else None
    if podfile is None:
        # A project can live one level below the Podfile (common for app/ and Podfile).
        for parent in [root.parent, root.parent.parent]:
            candidate = parent / "Podfile"
            if candidate.exists():
                podfile = candidate
                break
    package_swift = root / "Package.swift" if (root / "Package.swift").exists() else None
    package_text = read_text(package_swift) if package_swift else ""

    pbx_texts: dict[str, str] = {}
    targets: list[TargetInfo] = []
    deployment: list[str] = []
    for project in projects:
        pbx = project / "project.pbxproj"
        text = read_text(pbx)
        if text:
            pbx_texts[str(pbx)] = text
            targets.extend(_target_names(text))
            deployment.extend(_deployment_targets(text))
    if package_text:
        m = re.search(r"\.iOS\(\.v(\d+)(?:_(\d+))?\)", package_text)
        if m:
            deployment.append(f"{m.group(1)}.{m.group(2) or 0}")
    deployment = sorted(set(deployment))

    project_names = [t.name for t in targets]
    integrations = _integrations(root, podfile, package_text, pbx_texts, project_names)
    adapters = _adapters(pbx_texts)
    if not pbx_texts and package_text:
        combined = package_text
    else:
        combined = "\n".join(pbx_texts.values())
    plist_info = _plist_info(root, combined)

    source_files = [
        p for p in iter_files(root, {".swift", ".m", ".mm", ".h"})
    ]
    source = _source_info(source_files, package_text)

    issues: list[str] = []
    if not projects and not package_swift:
        issues.append("未找到 .xcodeproj 或 Package.swift，确认这是 iOS 工程根目录。")
    if len(integrations) > 1:
        issues.append("检测到多种集成方式：" + " / ".join(integrations) + "；必须只保留一种。")
    for v in deployment:
        if not _has_min_ios(v):
            issues.append(f"Deployment Target {v} < 15.0。")
            break
    if integrations and not source.has_import:
        issues.append("已有依赖，但源码中未找到 import AlxAds / #import <AlxAds/...>。")
    if integrations and not source.has_initialize:
        issues.append("已有依赖，但未找到 AlxSdk.initializeSDK / initializeSDKWithToken 调用。")

    probe_obj = Probe(
        root=root,
        projects=projects,
        workspaces=workspaces,
        podfile=podfile,
        package_swift=package_swift,
        pbxproj_texts=pbx_texts,
        targets=targets,
        deployment_targets=deployment,
        integrations=integrations,
        adapters=adapters,
        plist=plist_info,
        source=source,
        issues=issues,
    )
    return probe_obj


def recommended_method(p: Probe) -> str:
    if len(p.integrations) > 1:
        return "cleanup"
    if "cocoapods" in p.integrations:
        return "cocoapods"
    if "spm" in p.integrations:
        return "spm"
    if "manual" in p.integrations:
        return "manual"
    if p.podfile:
        return "cocoapods"
    return "spm"


def next_steps(p: Probe) -> list[str]:
    if not p.projects and not p.package_swift:
        return ["确认 --root 指向包含 .xcodeproj / Package.swift 的宿主工程根目录。"]
    if len(p.integrations) > 1:
        return ["先清理重复集成，只保留一种方式（见 references/integration-methods.md）。"]
    if not p.integrations:
        if p.podfile:
            return ["在 Podfile 的目标 target 中加入 pod 'RixEngineAds'，执行 pod install。"]
        return [
            "添加 SPM 依赖：ruby .agents/skills/rixengine-ads-ios-integration/scripts/add_spm_dependency.rb --project <App>.xcodeproj --target <Target>",
            "或按 references/integration-methods.md 在 Xcode 中添加包。",
        ]
    steps = ["运行 scripts/verify_integration.py 做静态验收。"]
    if not p.source.has_initialize:
        steps.append("按 references/sdk-api.md 添加主线程初始化。")
    if p.plist.skad_count == 0:
        steps.append("用 assets/Info.plist.fragment.plist 合并 SKAdNetworkItems。")
    return steps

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
    build_config_list: str = ""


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
        build_config_list = ""
        for j in range(i + 1, min(len(lines), i + 80)):
            if lines[j].strip() == "};":
                break
            m = re.search(r"productType\s*=\s*\"([^\"]+)\"", lines[j])
            if m:
                product_type = m.group(1)
            m_cfg = re.search(r"buildConfigurationList\s*=\s*([0-9A-Fa-f]{24})\b", lines[j])
            if m_cfg:
                build_config_list = m_cfg.group(1)
        out.append(
            TargetInfo(
                name=name,
                product_type=product_type,
                uuid=uuid,
                build_config_list=build_config_list,
            )
        )
    return out


def _parse_build_configs(text: str) -> tuple[dict[str, list[str]], dict[str, str]]:
    """Map XCConfigurationList UUID -> [XCBuildConfiguration UUID] and cfg UUID -> block text."""
    config_lists: dict[str, list[str]] = {}
    config_blocks: dict[str, str] = {}

    for m in re.finditer(
        r"([0-9A-Fa-f]{24})\s*(?:/\*[^*]*\*/)?\s*=\s*\{\s*isa\s*=\s*XCConfigurationList;(.*?)\n\s*\};",
        text,
        re.S,
    ):
        list_uuid, body = m.group(1), m.group(2)
        cfgs = re.findall(r"([0-9A-Fa-f]{24})\s*(?:/\*[^*]*\*/)?\s*,", body)
        if cfgs:
            config_lists[list_uuid] = cfgs

    for m in re.finditer(
        r"([0-9A-Fa-f]{24})\s*(?:/\*[^*]*\*/)?\s*=\s*\{\s*isa\s*=\s*XCBuildConfiguration;(.*?)\n\s*\};",
        text,
        re.S,
    ):
        config_blocks[m.group(1)] = m.group(2)

    return config_lists, config_blocks


def _non_test_target_config_texts(text: str, targets: list[TargetInfo]) -> str:
    """Return concatenated XCBuildConfiguration blocks for non-test targets (preferring app targets)."""
    non_test = [
        t for t in targets
        if not t.product_type.endswith(("unit-test", "ui-testing"))
    ]
    # Prefer application targets first so Info.plist / deployment target checks prioritize the app.
    non_test.sort(key=lambda t: (0 if "application" in t.product_type else 1))
    if not non_test:
        return text
    config_lists, config_blocks = _parse_build_configs(text)
    chunks: list[str] = []
    for t in non_test:
        for cfg_uuid in config_lists.get(t.build_config_list, []):
            block = config_blocks.get(cfg_uuid)
            if block:
                chunks.append(block)
    return "\n".join(chunks) if chunks else text


def _deployment_targets(text: str, targets: list[TargetInfo] | None = None) -> list[str]:
    scope = _non_test_target_config_texts(text, targets) if targets else text
    found = sorted({m.group(1) for m in PBX_DEPLOYMENT_RE.finditer(scope)})
    if found:
        return found
    return sorted({m.group(1) for m in PBX_DEPLOYMENT_RE.finditer(text)})


def has_min_ios(version: str, minimum: tuple[int, int] = (15, 0)) -> bool:
    try:
        parts = [int(x) for x in version.split(".")[:2]]
        while len(parts) < 2:
            parts.append(0)
        return (parts[0], parts[1]) >= minimum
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


def _strip_line_comments(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines()
        if not line.lstrip().startswith("//")
    )


def _source_info(files: list[Path], package_swift_text: str) -> SourceInfo:
    info = SourceInfo()
    placeholders: set[str] = set()
    for p in files:
        if p.suffix.lower() not in {".swift", ".m", ".mm", ".h"}:
            continue
        text = read_text(p)
        if not text:
            continue
        code = _strip_line_comments(text)
        placeholders.update(PLACEHOLDER_RE.findall(code))
        if re.search(r"^\s*(?:import\s+AlxAds\b|#import\s*<AlxAds/)", code, re.M):
            info.has_import = True
            info.sample_files.append(str(p))
        if re.search(r"AlxSdk\.initializeSDK\s*\(|initializeSDKWithToken\s*:", code):
            info.has_initialize = True
            info.sample_files.append(str(p))
        if re.search(r"AlxSdk\.setHost\s*\(|setHostWithHostUrl\s*:", code):
            info.has_set_host = True
            if not _inside_debug(text, re.compile(r"AlxSdk\.setHost\s*\(|setHostWithHostUrl\s*:")):
                info.set_host_outside_debug = True
        if re.search(r"AlxSdk\.setDebug\s*\(|\[\s*AlxSdk\s+setDebug\s*:", code):
            info.has_set_debug = True
            if not _inside_debug(text, re.compile(r"AlxSdk\.setDebug\s*\(|\[\s*AlxSdk\s+setDebug\s*:")):
                info.set_debug_outside_debug = True
        if DEPRECATED_BIDDING_RE.search(code):
            info.deprecated_bidding = True

    if package_swift_text:
        placeholders.update(PLACEHOLDER_RE.findall(package_swift_text))
    info.placeholders = sorted(placeholders)
    info.sample_files = sorted(set(info.sample_files))[:20]
    return info


def _is_debug_condition(expr: str) -> bool:
    """Return True if a #if/#elif/#ifdef condition enables DEBUG (and is not negated)."""
    if expr.startswith("#ifndef"):
        return False
    if re.search(r"!\s*DEBUG\b", expr):
        return False
    return bool(re.search(r"\bDEBUG\b", expr))


def _inside_debug(text: str, pattern: re.Pattern[str]) -> bool:
    """Track #if DEBUG / #else / #endif blocks; returns True if every match is inside DEBUG."""
    if not pattern.search(text):
        return False
    # Each frame: [currently_in_debug, any_branch_was_debug]
    stack: list[list[bool]] = []
    found_outside = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("//"):
            continue
        if stripped.startswith("#if"):
            is_dbg = _is_debug_condition(stripped)
            stack.append([is_dbg, is_dbg])
        elif stripped.startswith(("#elseif", "#elif")):
            if stack:
                is_dbg = _is_debug_condition(stripped)
                stack[-1][0] = is_dbg
                stack[-1][1] = stack[-1][1] or is_dbg
        elif stripped.startswith("#else"):
            if stack:
                # If the #if/#elif branch was DEBUG, #else is non-DEBUG.
                stack[-1][0] = not stack[-1][1]
        elif stripped.startswith("#endif"):
            if stack:
                stack.pop()
        elif pattern.search(line):
            if not any(frame[0] for frame in stack):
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
    if podfile:
        pod_text = "\n".join(
            line for line in read_text(podfile).splitlines()
            if not line.lstrip().startswith("#")
        )
        if re.search(r"\bpod\s+['\"]RixEngineAds['\"]", pod_text):
            local_podfile = podfile.parent == root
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
        if "productName = RixEngineAds" in text or "rixengine-ios-sdk" in text.lower():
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


def _adapters(pbx_texts: dict[str, str], source_files: list[Path] | None = None) -> dict[str, list[str]]:
    platforms: dict[str, list[str]] = {}
    sources_to_scan = list(pbx_texts.values())
    if source_files:
        sources_to_scan.extend(p.name for p in source_files)
    for text in sources_to_scan:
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
    plist_search_chunks: list[str] = []
    for project in projects:
        pbx = project / "project.pbxproj"
        text = read_text(pbx)
        if text:
            pbx_texts[str(pbx)] = text
            proj_targets = _target_names(text)
            targets.extend(proj_targets)
            deployment.extend(_deployment_targets(text, proj_targets))
            plist_search_chunks.append(_non_test_target_config_texts(text, proj_targets))
    if package_text:
        m = re.search(r"\.iOS\(\.v(\d+)(?:_(\d+))?\)", package_text)
        if m:
            deployment.append(f"{m.group(1)}.{m.group(2) or 0}")
    deployment = sorted(set(deployment))

    source_files = [
        p for p in iter_files(root, {".swift", ".m", ".mm", ".h"})
    ]
    project_names = [t.name for t in targets]
    integrations = _integrations(root, podfile, package_text, pbx_texts, project_names)
    adapters = _adapters(pbx_texts, source_files)
    if not pbx_texts and package_text:
        combined = package_text
    else:
        combined = "\n".join(plist_search_chunks) if plist_search_chunks else "\n".join(pbx_texts.values())
    plist_info = _plist_info(root, combined)

    source = _source_info(source_files, package_text)

    issues: list[str] = []
    if not projects and not package_swift:
        issues.append("未找到 .xcodeproj 或 Package.swift，确认这是 iOS 工程根目录。")
    if len(integrations) > 1:
        issues.append("检测到多种集成方式：" + " / ".join(integrations) + "；必须只保留一种。")
    for v in deployment:
        if not has_min_ios(v):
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

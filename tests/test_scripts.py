#!/usr/bin/env python3
"""Unit tests for RixEngine Ads iOS skill helper scripts."""

from __future__ import annotations

import plistlib
import re
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import _probe  # noqa: E402
import merge_info_plist  # noqa: E402
import verify_integration  # noqa: E402


SAMPLE_PBXPROJ_TEMPLATE = """// !$*UTF8*$!
{
\tobjectVersion = 56;
\tobjects = {
\t\t111111111111111111111111 /* MyApp */ = {
\t\t\tisa = PBXNativeTarget;
\t\t\tbuildConfigurationList = AAAAAAAAAAAAAAAAAAAAAAAA /* Build configuration list for PBXNativeTarget "MyApp" */;
\t\t\tname = MyApp;
\t\t\tproductType = "com.apple.product-type.application";
\t\t};
\t\t222222222222222222222222 /* MyAppTests */ = {
\t\t\tisa = PBXNativeTarget;
\t\t\tbuildConfigurationList = BBBBBBBBBBBBBBBBBBBBBBBB /* Build configuration list for PBXNativeTarget "MyAppTests" */;
\t\t\tname = MyAppTests;
\t\t\tproductType = "com.apple.product-type.bundle.unit-test";
\t\t};
\t\tAAAAAAAAAAAAAAAAAAAAAAAA /* Build configuration list for PBXNativeTarget "MyApp" */ = {
\t\t\tisa = XCConfigurationList;
\t\t\tbuildConfigurations = (
\t\t\t\tCCCCCCCCCCCCCCCCCCCCCCCC /* Debug */,
\t\t\t);
\t\t};
\t\tBBBBBBBBBBBBBBBBBBBBBBBB /* Build configuration list for PBXNativeTarget "MyAppTests" */ = {
\t\t\tisa = XCConfigurationList;
\t\t\tbuildConfigurations = (
\t\t\t\tDDDDDDDDDDDDDDDDDDDDDDDD /* Debug */,
\t\t\t);
\t\t};
\t\tCCCCCCCCCCCCCCCCCCCCCCCC /* Debug */ = {
\t\t\tisa = XCBuildConfiguration;
\t\t\tbuildSettings = {
\t\t\t\tINFOPLIST_FILE = MyApp/Info.plist;
\t\t\t\tIPHONEOS_DEPLOYMENT_TARGET = __APP_IOS__;
\t\t\t\t__EXTRA_APP_SETTINGS__
\t\t\t};
\t\t\tname = Debug;
\t\t};
\t\tDDDDDDDDDDDDDDDDDDDDDDDD /* Debug */ = {
\t\t\tisa = XCBuildConfiguration;
\t\t\tbuildSettings = {
\t\t\t\tINFOPLIST_FILE = MyAppTests/Info.plist;
\t\t\t\tIPHONEOS_DEPLOYMENT_TARGET = __TEST_IOS__;
\t\t\t};
\t\t\tname = Debug;
\t\t};
\t\t__EXTRA_OBJECTS__
\t};
}
"""


def make_pbxproj(
    app_ios: str = "15.0",
    test_ios: str = "13.0",
    extra_app_settings: str = "",
    extra_objects: str = "",
) -> str:
    return (
        SAMPLE_PBXPROJ_TEMPLATE.replace("__APP_IOS__", app_ios)
        .replace("__TEST_IOS__", test_ios)
        .replace("__EXTRA_APP_SETTINGS__", extra_app_settings)
        .replace("__EXTRA_OBJECTS__", extra_objects)
    )


class TestProbeHelpers(unittest.TestCase):
    def test_has_min_ios(self) -> None:
        self.assertTrue(_probe.has_min_ios("15.0"))
        self.assertTrue(_probe.has_min_ios("15.2"))
        self.assertTrue(_probe.has_min_ios("16"))
        self.assertFalse(_probe.has_min_ios("14.5"))
        self.assertFalse(_probe.has_min_ios("13.0"))
        self.assertFalse(_probe.has_min_ios("15.0", minimum=(15, 2)))
        self.assertFalse(_probe.has_min_ios("invalid"))

    def test_inside_debug_branches(self) -> None:
        pat = re.compile(r"AlxSdk\.setDebug\s*\(")

        self.assertTrue(
            _probe._inside_debug(
                "#if DEBUG\nAlxSdk.setDebug(true)\n#endif\n",
                pat,
            )
        )
        self.assertFalse(
            _probe._inside_debug(
                "#if !DEBUG\nAlxSdk.setDebug(true)\n#endif\n",
                pat,
            )
        )
        self.assertFalse(
            _probe._inside_debug(
                "#ifndef DEBUG\nAlxSdk.setDebug(true)\n#endif\n",
                pat,
            )
        )
        self.assertFalse(
            _probe._inside_debug(
                "#if DEBUG\nprint(\"ok\")\n#else\nAlxSdk.setDebug(true)\n#endif\n",
                pat,
            )
        )
        self.assertTrue(
            _probe._inside_debug(
                "// AlxSdk.setDebug(true)\n#if DEBUG\nAlxSdk.setDebug(true)\n#endif\n",
                pat,
            )
        )


class TestProbeAndVerifyIntegration(unittest.TestCase):
    def _create_host(
        self,
        tmp: str,
        *,
        app_ios: str = "15.0",
        test_ios: str = "13.0",
        spm: bool = True,
        podfile_text: str | None = None,
        swift_code: str = 'import AlxAds\nAlxSdk.initializeSDK(token: "t", sid: "s", appId: "a")\n',
        extra_app_settings: str = "",
        extra_files: dict[str, str] | None = None,
    ) -> Path:
        root = Path(tmp)
        xcodeproj = root / "MyApp.xcodeproj"
        xcodeproj.mkdir()
        extra_objects = ""
        if spm:
            extra_objects = 'EEEEEEEEEEEEEEEEEEEEEEEE = { isa = XCRemoteSwiftPackageReference; repositoryURL = "https://github.com/rixenginesdk/RixEngine-iOS-SDK"; };'
        (xcodeproj / "project.pbxproj").write_text(
            make_pbxproj(
                app_ios=app_ios,
                test_ios=test_ios,
                extra_app_settings=extra_app_settings,
                extra_objects=extra_objects,
            ),
            encoding="utf-8",
        )

        app_dir = root / "MyApp"
        app_dir.mkdir()
        with (app_dir / "Info.plist").open("wb") as f:
            plistlib.dump(
                {
                    "NSUserTrackingUsageDescription": "Track for ads",
                    "SKAdNetworkItems": [{"SKAdNetworkIdentifier": "su67r6k2v3.skadnetwork"}],
                },
                f,
            )
        (app_dir / "AppDelegate.swift").write_text(swift_code, encoding="utf-8")

        tests_dir = root / "MyAppTests"
        tests_dir.mkdir()
        with (tests_dir / "Info.plist").open("wb") as f:
            plistlib.dump({}, f)

        if podfile_text is not None:
            (root / "Podfile").write_text(podfile_text, encoding="utf-8")

        if extra_files:
            for rel, content in extra_files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
        return root

    def test_clean_spm_ignores_test_target_deployment_and_plist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._create_host(
                tmp,
                app_ios="15.0",
                test_ios="13.0",
                podfile_text="# pod 'RixEngineAds'\n",
            )
            p = _probe.probe(root)
            self.assertEqual(p.integrations, ["spm"])
            self.assertEqual(p.deployment_targets, ["15.0"])
            self.assertTrue(p.plist.path.endswith("MyApp/Info.plist"))
            checks = verify_integration.run_checks(p, expect="spm")
            errors = [c for c in checks if c.level == "error"]
            self.assertEqual(errors, [])

    def test_app_below_ios15_is_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._create_host(tmp, app_ios="14.0")
            p = _probe.probe(root)
            checks = verify_integration.run_checks(p, expect=None)
            codes = {c.code for c in checks if c.level == "error"}
            self.assertIn("DEPLOYMENT_TARGET", codes)

    def test_adapter_conflict_detected_on_disk_for_xcode16_synced_groups(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._create_host(
                tmp,
                extra_files={
                    "MyApp/Adapters/AlxAdmobBannerAdapter.swift": "// swift adapter\n",
                    "MyApp/Adapters/AlxAdmobBannerAdapter.m": "// objc adapter\n",
                },
            )
            p = _probe.probe(root)
            self.assertIn("admob", p.adapters)
            checks = verify_integration.run_checks(p, expect=None)
            codes = {c.code for c in checks}
            self.assertIn("ADAPTER_LANGUAGE_CONFLICT", codes)
            self.assertIn("NO_GAD_APP_ID", codes)

    def test_debug_warning_for_set_debug_in_else(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._create_host(
                tmp,
                swift_code=(
                    "import AlxAds\n"
                    "AlxSdk.initializeSDK(token: \"t\", sid: \"s\", appId: \"a\")\n"
                    "#if DEBUG\n"
                    "print(\"dbg\")\n"
                    "#else\n"
                    "AlxSdk.setDebug(true)\n"
                    "#endif\n"
                ),
            )
            p = _probe.probe(root)
            checks = verify_integration.run_checks(p, expect=None)
            codes = {c.code for c in checks if c.level == "warning"}
            self.assertIn("SETDEBUG_OUTSIDE_DEBUG", codes)


class TestMergeInfoPlist(unittest.TestCase):
    def test_create_missing_plist_and_dedupe_skad(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plist_path = root / "MyApp" / "Info.plist"
            rc = merge_info_plist.main_args(
                [
                    "--plist",
                    str(plist_path),
                    "--create",
                    "--att-description",
                    "Custom ATT",
                    "--write",
                ]
            ) if hasattr(merge_info_plist, "main_args") else None
            if rc is None:
                # Invoke via sys.argv patching
                old_argv = sys.argv
                try:
                    sys.argv = [
                        "merge_info_plist.py",
                        "--plist",
                        str(plist_path),
                        "--create",
                        "--att-description",
                        "Custom ATT",
                        "--write",
                    ]
                    rc = merge_info_plist.main()
                finally:
                    sys.argv = old_argv
            self.assertEqual(rc, 0)
            self.assertTrue(plist_path.is_file())
            with plist_path.open("rb") as f:
                data = plistlib.load(f)
            self.assertEqual(data["NSUserTrackingUsageDescription"], "Custom ATT")
            self.assertGreater(len(data["SKAdNetworkItems"]), 0)

            # Second run should be idempotent and not duplicate SKAdNetworkItems
            count_before = len(data["SKAdNetworkItems"])
            old_argv = sys.argv
            try:
                sys.argv = [
                    "merge_info_plist.py",
                    "--plist",
                    str(plist_path),
                    "--write",
                ]
                rc2 = merge_info_plist.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(rc2, 0)
            with plist_path.open("rb") as f:
                data2 = plistlib.load(f)
            self.assertEqual(len(data2["SKAdNetworkItems"]), count_before)


if __name__ == "__main__":
    unittest.main()

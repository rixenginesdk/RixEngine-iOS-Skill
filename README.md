# RixEngine Ads iOS Integration Skill

English | [中文](README_ZH.md)

An Agent Skill that helps AI coding assistants integrate the **RixEngine Ads SDK for iOS** into a host iOS app. The SDK package is `RixEngineAds`; the code module is `AlxAds`.

Instead of asking developers to copy README snippets by hand, the skill gives an agent a reproducible workflow: inspect the host project, choose an integration method, modify the project safely, wire ad formats and mediation adapters, and verify the result.

Compatible with **RixEngine Ads SDK 2.3.0** · iOS 15+ · Xcode 16+.

## What it covers

- **Integration methods** — CocoaPods, Swift Package Manager, and manual `AlxAds.xcframework`
- **SDK setup** — initialization, host/debug configuration, privacy consent, extra parameters
- **Ad formats** — splash, interstitial, rewarded video, banner, native
- **Mediation adapters** — Google AdMob/GAM, AppLovin MAX, TopOn, Unity LevelPlay
- **Privacy** — ATT, SKAdNetwork, GDPR/CCPA/COPPA, Info.plist
- **Verification** — project probing, static acceptance checks, build commands, runtime smoke-test checklist

## Repository layout

```text
.
├── SKILL.md                  # the skill instruction entry point
├── references/               # on-demand SDK/API, formats, mediation, privacy, troubleshooting
├── scripts/                  # project probing, verification, project patching, plist merging
├── assets/                   # Info.plist fragment, Swift/ObjC config templates
├── README.md
├── README_ZH.md
└── LICENSE
```

The skill is self-contained. An agent only needs `SKILL.md`; it loads files from `references/` and `assets/` when needed.

## Install

### DeepSeek Harness (and agents that discover `.agents/skills`)

From the host app root:

```bash
mkdir -p .agents/skills
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  .agents/skills/rixengine-ads-ios-integration
```

DeepSeek Harness discovers the skill on the next turn. The skill name is `rixengine-ads-ios-integration`.

If you will commit the skill files into the host app repository, remove the nested Git metadata first:

```bash
rm -rf .agents/skills/rixengine-ads-ios-integration/.git
```

### Claude Code

```bash
mkdir -p .claude/skills
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  .claude/skills/rixengine-ads-ios-integration
rm -rf .claude/skills/rixengine-ads-ios-integration/.git
```

### Other agents

Clone this repository and point the agent at [`SKILL.md`](SKILL.md), or copy the repository into the tool's skill directory. Any agent that supports the `SKILL.md` + references pattern can use it.

## Use it

Prompt the agent with the host project, integration preference, and credentials:

```text
Use the rixengine-ads-ios-integration skill to integrate RixEngineAds 2.3.0
into this iOS app with SPM. Here are token/sid/appId and ad unit IDs: ...
```

The agent is instructed to:

1. Run `scripts/detect_ios_project.py` and report what it found.
2. Pick CocoaPods / SPM / manual integration (or follow your preference).
3. Install the dependency and configure the target safely.
4. Add Info.plist, ATT/SKAdNetwork, and initialization.
5. Implement the requested ad formats and, if needed, mediation adapters.
6. Run `scripts/verify_integration.py` and build before claiming success.

It will ask for missing credentials instead of inventing them, and it will not use the demo credentials as production values.

## Helper scripts

Run these from the skill root, or with the full path from the host app root.

| Script | Purpose |
| --- | --- |
| `scripts/detect_ios_project.py` | Inspect targets, deployment target, existing integration, Info.plist, adapters, and duplicate-integration risks |
| `scripts/verify_integration.py` | Static acceptance: dependency method, module import, initialization, ATT/SKAdNetwork, `-ObjC`, deprecated bidding APIs, adapter language conflicts |
| `scripts/add_spm_dependency.rb` | Idempotently add the `RixEngineAds` SPM product to an Xcode target, reusing an existing local/remote package |
| `scripts/add_xcframework.rb` | Add `AlxAds.xcframework` with Link + Embed & Sign and optional `-ObjC` |
| `scripts/merge_info_plist.py` | Idempotently merge ATT, SKAdNetwork, URL schemes, `RixEngineHost`, and AdMob App ID into Info.plist |

Examples:

```bash
python3 scripts/detect_ios_project.py --root /path/to/host
python3 scripts/verify_integration.py --root /path/to/host
ruby scripts/add_spm_dependency.rb --project App.xcodeproj --target App
python3 scripts/merge_info_plist.py --plist App/Info.plist --write
```

## Requirements

| Tool | Requirement |
| --- | --- |
| Xcode | 16.0 or later |
| iOS | 15.0 or later |
| Python | 3.9+ (probe/verify/plist scripts) |
| Ruby + `xcodeproj` | Only for the two project-patching scripts; the gem ships with CocoaPods |

## Safety rules the skill enforces

- One integration method per target. CocoaPods + SPM + manual framework must not be mixed.
- No invented credentials. Missing `token` / `sid` / `appId` / ad unit IDs stay as `YOUR_*` placeholders and are reported as pending items.
- No test host or debug logging in Release; `setHost` / `setDebug` belong in `#if DEBUG`.
- No global ATS opt-out; use domain exceptions if a creative really needs HTTP.
- No “done” without static checks and a build, and no-fill is not treated as an integration failure.

## Versioning

The references are written against **RixEngine Ads SDK 2.3.0**. When the SDK version, package URL, or adapter matrix changes, update:

- `references/sdk-api.md`
- `references/integration-methods.md`
- `references/mediation.md`
- `assets/Info.plist.fragment.plist`

## Related

- [RixEngine Ads SDK for iOS](https://github.com/rixenginesdk/RixEngine-iOS-SDK)
- SDK documentation: [`README.md`](https://github.com/rixenginesdk/RixEngine-iOS-SDK/blob/main/README.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).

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

The skill is a directory: `SKILL.md` plus `references/`, `scripts/`, and `assets/`. Install it wherever your agent looks for skills.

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

### Codex

Codex reads the same `SKILL.md` package. It scans `.agents/skills` from the current directory up to the repository root and also reads `~/.agents/skills` for every repository, so the DeepSeek Harness clone already works for Codex.

```bash
# project scope — also picked up by Antigravity and other `.agents` agents
mkdir -p .agents/skills
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  .agents/skills/rixengine-ads-ios-integration
rm -rf .agents/skills/rixengine-ads-ios-integration/.git

# or user scope — available in every repository
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  ~/.agents/skills/rixengine-ads-ios-integration
```

Invoke it as `$rixengine-ads-ios-integration`, or open `/skills` and pick it from the list. Codex also reads `$CODEX_HOME/skills` (`~/.codex/skills`), where `$skill-installer` puts installed skills. To disable the skill without deleting it, add this to `~/.codex/config.toml`:

```toml
[[skills.config]]
name = "rixengine-ads-ios-integration"
enabled = false
```

### Google Antigravity (反重力)

Antigravity uses the same skill format and also discovers workspace skills in `.agents/skills`. It accepts `.agent/`, `_agents/`, and `_agent/` as folder names too, and walks up from the workspace folder to the repository root, so the DeepSeek Harness clone works unchanged.

For a machine-wide install, put it in Antigravity's global config instead:

```bash
mkdir -p ~/.gemini/config/skills
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  ~/.gemini/config/skills/rixengine-ads-ios-integration
rm -rf ~/.gemini/config/skills/rixengine-ads-ios-integration/.git
```

Antigravity injects only each skill's `name` and `description` until it actually opens the skill, so name it in the prompt: "use the rixengine-ads-ios-integration skill". When two skills share a name, the workspace copy wins over the global one.

### WorkBuddy

WorkBuddy (Tencent) has no documented `.agents/skills` scan: skills are installed from a local package through the app, so a `git clone` into the project is ignored. Package the repository and upload it instead:

```bash
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  /tmp/rixengine-ads-ios-integration
rm -rf /tmp/rixengine-ads-ios-integration/.git
(cd /tmp && zip -r rixengine-ads-ios-integration.zip rixengine-ads-ios-integration)
```

In WorkBuddy, open **Skills (技能) → Add skill (添加技能) → Upload skill (上传技能)** and select the zip. WorkBuddy scans third-party skills before installing them, then lists the skill under installed, where you can enable or disable it. If the file picker rejects the package, follow the layout it asks for and keep `SKILL.md` next to `references/`, `scripts/`, and `assets/` inside the package's top-level skill folder.

Two things to know before relying on it:

- WorkBuddy runs the task in a workspace it manages, so reachability of your Xcode project and of `python3` / `ruby` / `xcodebuild` depends on the environment it executes in. If the toolchain is missing, the agent still produces the code and configuration changes and leaves the build and `verify_integration.py` steps for you.
- Upload the whole package, not a single file: `SKILL.md`, `references/`, `scripts/`, and `assets/` must stay together.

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

The install paths in [Install](#install) follow each agent product's own conventions: `.agents/skills` for DeepSeek Harness, Codex, and Antigravity; `~/.agents/skills` and `~/.codex/skills` for Codex; `~/.gemini/config/skills` for Antigravity; package upload for WorkBuddy. Re-check them when those products change.

## Related

- [RixEngine Ads SDK for iOS](https://github.com/rixenginesdk/RixEngine-iOS-SDK)
- SDK documentation: [`README.md`](https://github.com/rixenginesdk/RixEngine-iOS-SDK/blob/main/README.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).

# RixEngine Ads iOS 集成 Skill

[English](README.md) | 中文

一份帮助 AI 编程助手把 **RixEngine Ads SDK for iOS** 接入宿主 App 的 Agent Skill。SDK 的包名是 `RixEngineAds`，代码模块名是 `AlxAds`。

它让 AI 不再靠手工复制 README 片段，而是按一套可复现的流程执行：侦察宿主工程 → 选择集成方式 → 安全修改工程 → 接入广告位/聚合适配 → 静态检查与编译验收。

适配 **RixEngine Ads SDK 2.3.0** · iOS 15+ · Xcode 16+。

## 覆盖范围

- **集成方式** —— CocoaPods、Swift Package Manager、手动 `AlxAds.xcframework`
- **SDK 配置** —— 初始化、host/debug 配置、隐私 consent、扩展参数
- **广告格式** —— 开屏、插屏、激励视频、Banner、原生
- **聚合适配** —— Google AdMob/GAM、AppLovin MAX、TopOn、Unity LevelPlay
- **隐私合规** —— ATT、SKAdNetwork、GDPR/CCPA/COPPA、Info.plist
- **验收** —— 工程侦察、静态校验、构建命令、运行冒烟清单

## 目录结构

```text
.
├── SKILL.md                  # Skill 入口指令
├── references/               # 按需读取的 API、格式、聚合、隐私、排障文档
├── scripts/                  # 工程侦察、校验、工程修改、plist 合并脚本
├── assets/                   # Info.plist 片段、Swift/ObjC 配置模板
├── README.md
├── README_ZH.md
└── LICENSE
```

Skill 是自包含的：Agent 只需要先读 `SKILL.md`，需要细节时再加载 `references/` 和 `assets/`。

## 安装

Skill 就是一个目录：`SKILL.md` 加 `references/`、`scripts/`、`assets/`。放到你所用 Agent 会扫描的位置即可。

### DeepSeek Harness（以及其他会扫描 `.agents/skills` 的 Agent）

在宿主 App 根目录执行：

```bash
mkdir -p .agents/skills
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  .agents/skills/rixengine-ads-ios-integration
```

DeepSeek Harness 会在下一轮自动发现该 skill，名称是 `rixengine-ads-ios-integration`。

如果准备把 skill 文件提交进宿主工程，先去掉克隆下来的 Git 元数据：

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

Codex 读取同一套 `SKILL.md` 技能包：它从当前目录逐级向上扫描 `.agents/skills`，直到仓库根目录，另外还会读取用户级的 `~/.agents/skills`。DeepSeek Harness 那一节的克隆命令对 Codex 直接可用。

```bash
# 工程级（反重力等扫描 .agents 的 Agent 也会读到）
mkdir -p .agents/skills
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  .agents/skills/rixengine-ads-ios-integration
rm -rf .agents/skills/rixengine-ads-ios-integration/.git

# 或者用户级（所有仓库可用）
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  ~/.agents/skills/rixengine-ads-ios-integration
```

调用时写 `$rixengine-ads-ios-integration`，或打开 `/skills` 在列表中选择。Codex 也会读取 `$CODEX_HOME/skills`（即 `~/.codex/skills`，`$skill-installer` 安装的位置）。想保留文件但停用技能，可在 `~/.codex/config.toml` 加：

```toml
[[skills.config]]
name = "rixengine-ads-ios-integration"
enabled = false
```

### Google Antigravity（反重力）

反重力用同样的技能格式，也会扫描工作区里的 `.agents/skills`——`.agent/`、`_agents/`、`_agent/` 这几个目录名同样识别，并且会从当前工作目录逐级向上找到仓库根目录。所以 DeepSeek Harness 的克隆方式原样可用。

如果要机器级安装，放进反重力的全局配置目录：

```bash
mkdir -p ~/.gemini/config/skills
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  ~/.gemini/config/skills/rixengine-ads-ios-integration
rm -rf ~/.gemini/config/skills/rixengine-ads-ios-integration/.git
```

反重力平时只注入技能的 `name` 和 `description`，真正用到时才读 `SKILL.md`，所以对话里直接点名：“使用 rixengine-ads-ios-integration skill”。同名冲突时，工作区技能优先于全局技能。

### WorkBuddy

WorkBuddy（腾讯）没有公开的 `.agents/skills` 扫描机制：技能要在客户端里从本地技能包安装，因此把仓库 `git clone` 到工程目录对它不起作用。先把仓库打包，再上传：

```bash
git clone --depth 1 https://github.com/rixenginesdk/RixEngine_iOS_Skill.git \
  /tmp/rixengine-ads-ios-integration
rm -rf /tmp/rixengine-ads-ios-integration/.git
(cd /tmp && zip -r rixengine-ads-ios-integration.zip rixengine-ads-ios-integration)
```

打开 WorkBuddy 左侧「专家 · 技能 · 连接器」→ 技能 → 添加技能 → 上传技能，选择这个 zip。WorkBuddy 会对第三方技能做安装前检查，装好后进入「已安装」列表，可以随时启用或关闭。如果客户端对包内结构有要求，按上传对话框的提示重新打包，确保 `SKILL.md` 与 `references/`、`scripts/`、`assets/` 同级，位于包内最外层的技能目录里。

依赖它之前，先确认两点：

- WorkBuddy 在它托管的工作空间里执行任务，能否访问你的 Xcode 工程、是否有 `python3` / `ruby` / `xcodebuild`，取决于实际执行的环境。工具链缺失时，它仍能完成代码与配置改动，构建和 `verify_integration.py` 需要你在本机执行。
- 要上传的是技能包整体，不是单个文件：`SKILL.md`、`references/`、`scripts/`、`assets/` 必须一起打包。

### 其他 Agent

克隆本仓库后，把 Agent 指向 [`SKILL.md`](SKILL.md)，或把仓库复制到该工具的 skill 目录。只要工具支持 `SKILL.md` + references 的组织方式，就可以使用。

## 使用方式

把宿主工程、集成偏好和凭证交给 Agent：

```text
使用 rixengine-ads-ios-integration skill，把 RixEngineAds 2.3.0 通过 SPM
接入这个 iOS App。token/sid/appId 和广告位 ID 是：...
```

Skill 会要求 Agent：

1. 先运行 `scripts/detect_ios_project.py`，汇报工程现状。
2. 选择 CocoaPods / SPM / 手动集成（或遵循你的指定）。
3. 安装依赖并安全配置 target。
4. 配置 Info.plist、ATT/SKAdNetwork 和初始化。
5. 实现所需广告格式；需要时接入聚合适配器。
6. 运行 `scripts/verify_integration.py` 并构建通过后才算完成。

缺少凭证时它会明确列为待补项，不会编造；也不会把 Demo 凭证当作生产配置。

## 辅助脚本

在 skill 根目录执行，或从宿主工程根目录用完整路径执行。

| 脚本 | 作用 |
| --- | --- |
| `scripts/detect_ios_project.py` | 侦察 target、部署目标、现有集成方式、Info.plist、适配器、重复集成风险 |
| `scripts/verify_integration.py` | 静态验收：集成方式、模块导入、初始化、ATT/SKAdNetwork、`-ObjC`、旧竞价 API、适配器语言冲突 |
| `scripts/add_spm_dependency.rb` | 幂等添加 `RixEngineAds` SPM product 到 Xcode target，复用已有本地/远程包 |
| `scripts/add_xcframework.rb` | 添加 `AlxAds.xcframework`，配置 Link + Embed & Sign，可选加 `-ObjC` |
| `scripts/merge_info_plist.py` | 幂等合并 ATT、SKAdNetwork、URL schemes、`RixEngineHost`、AdMob App ID |

示例：

```bash
python3 scripts/detect_ios_project.py --root /path/to/host
python3 scripts/verify_integration.py --root /path/to/host
ruby scripts/add_spm_dependency.rb --project App.xcodeproj --target App
python3 scripts/merge_info_plist.py --plist App/Info.plist --write
```

## 环境要求

| 工具 | 要求 |
| --- | --- |
| Xcode | 16.0 及以上 |
| iOS | 15.0 及以上 |
| Python | 3.9+（侦察/校验/plist 脚本） |
| Ruby + `xcodeproj` | 仅两个改工程脚本需要；安装 CocoaPods 时通常已带 |

## Skill 强制的安全规则

- 一个 target 只能保留一种集成方式，不能混用 CocoaPods、SPM、手动 framework。
- 不臆造凭证。缺少 `token` / `sid` / `appId` / 广告位 ID 时保留 `YOUR_*` 占位，并列为待补项。
- 测试 host 和 debug 日志不能进 Release；`setHost` / `setDebug` 放在 `#if DEBUG`。
- 不全局关闭 ATS；确实需要 HTTP 素材时按域名加例外。
- 没有静态检查和编译结果就不说“完成”；no-fill 不等于集成失败。

## 版本维护

references 按 **RixEngine Ads SDK 2.3.0** 编写。SDK 版本、包地址或适配器矩阵变化时，更新：

- `references/sdk-api.md`
- `references/integration-methods.md`
- `references/mediation.md`
- `assets/Info.plist.fragment.plist`

[安装](#安装) 里的路径遵循各 Agent 自己的约定：`.agents/skills` 用于 DeepSeek Harness、Codex、反重力；Codex 另有 `~/.agents/skills` 与 `~/.codex/skills`；反重力全局目录是 `~/.gemini/config/skills`；WorkBuddy 走技能包上传。对应产品改版时需要复核。

## 相关链接

- [RixEngine Ads SDK for iOS](https://github.com/rixenginesdk/RixEngine-iOS-SDK)
- SDK 文档：[`README_ZH.md`](https://github.com/rixenginesdk/RixEngine-iOS-SDK/blob/main/README_ZH.md)

## 开源协议

Apache License 2.0，见 [LICENSE](LICENSE)。

---
name: rixengine-ads-ios-integration
description: 帮助宿主 iOS App 集成 RixEngine Ads SDK（RixEngineAds / AlxAds 模块）：SPM、CocoaPods、手动 xcframework，初始化，开屏/插屏/激励视频/Banner/原生，AdMob/MAX/TopOn/LevelPlay 适配，隐私合规与编译验收。Use when the user asks to integrate, add, upgrade, or troubleshoot RixEngine Ads / AlxAds / RixEngineAds in an iOS app, or asks for an AI skill for this SDK.
---

# RixEngine Ads iOS 集成 Skill

把 **RixEngine Mobile Ads SDK for iOS** 正确接入宿主 App，并留下可复现的编译与静态验收证据。你的角色是 iOS 集成工程师，不是文档复读机：先侦察工程，再选集成方式，改代码，最后必须验证。

## 0. 不可违反的约束

1. **先读后写。** 先运行侦察脚本、读 `Podfile` / `Package.swift` / `project.pbxproj` / `Info.plist` / 现有初始化代码，再改任何文件。不要凭记忆假设工程结构。
2. **一个工程只能保留一种集成方式。** CocoaPods、SPM、手动 xcframework 三者只能选一个；重复集成会产生 `Multiple commands produce AlxAds.framework`，或重复符号/重复初始化。
3. **不臆造凭证。** `token`、`sid`、`appId`、广告位 ID、聚合平台 Key 必须来自用户或用户提供的配置文件。缺失时写 `YOUR_*` 占位并明确列为待补项，不要用 Demo 的测试凭证冒充正式配置。
4. **不破坏既有工程。** 不改与集成无关的 target、签名、Bundle ID、构建配置；不覆盖用户未提交的改动。修改 `project.pbxproj` 前先备份（脚本默认会备份）。
5. **主线程初始化。** `AlxSdk.initializeSDK(...)` 必须主线程调用；不要阻塞 `didFinishLaunching`，推荐首帧后 `DispatchQueue.main.async` 初始化。
6. **Debug 配置不能进 Release。** `AlxSdk.setHost(...)` 自定义测试域名、`AlxSdk.setDebug(true)` 必须包在 `#if DEBUG` 中。生产域名通过 `AlxSdk.setHost` 或 `Info.plist` 的 `RixEngineHost` 配置。
7. **不全局关闭 ATS。** 不要为了广告素材把 `NSAllowsArbitraryLoads` 设为 `true`；需要时按域名加 `NSExceptionDomains`。
8. **没有编译/静态验收证据，不说“已完成”。** 至少给出 `xcodebuild` 成功或失败原文，以及 `scripts/verify_integration.py` 的结果。广告是否填充取决于账号/地区/广告位，no-fill 不等于集成失败。

## 1. 开工前需要的信息

一次性向用户确认，不要逐条追问：

| 信息 | 必填 | 说明 |
| --- | --- | --- |
| 宿主工程路径 / target / scheme | 是 | 用于侦察与构建验收 |
| 语言 | 是 | Swift、Objective-C，或混编 |
| 集成方式偏好 | 否 | CocoaPods / SPM / 手动；用户不指定时按第 3 节决策 |
| `token` / `sid` / `appId` | 是 | RixEngine 后台创建应用后获得 |
| 广告位 ID | 按需 | 开屏、插屏、激励视频、Banner、原生分别的 ad unit ID |
| 自定义服务端地址 | 否 | 测试/私有化环境；生产一般使用默认或 `RixEngineHost` |
| 聚合平台 | 否 | AdMob/GAM、AppLovin MAX、TopOn、Unity LevelPlay，及各自 Key/广告位 |
| 隐私合规要求 | 否 | GDPR/CCPA/COPPA、ATT 弹窗文案、是否面向儿童 |

若用户没给广告位 ID，仍可完成集成与编译，但必须把“加载广告”留为待补项，不能伪造 ID 运行。

## 2. 工作流（按顺序执行）

> 命令约定：下面使用 `.agents/skills/rixengine-ads-ios-integration/scripts/...`（DeepSeek Harness、Codex、反重力 Antigravity 的工程级目录）。若本 `SKILL.md` 位于其他目录（如 `.claude/skills/...`、`~/.agents/skills/...`、`~/.gemini/config/skills/...` 或 WorkBuddy 上传包），请将路径前缀替换为本 `SKILL.md` 所在的实际目录；如果当前目录就是 skill 目录，直接用 `scripts/...`。


### Step 1 — 侦察

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/detect_ios_project.py --root <宿主工程根目录>
```

输出会给出：工程/target/scheme、部署目标、现有集成方式、重复集成风险、Info.plist 关键项、已有 `AlxAds` 引用、推荐下一步。把结果摘要给用户，再开始改。

若目录不是 iOS 工程（例如纯 Android），停止并说明本 skill 不适用；若为 Flutter / React Native / Unity 导出工程，需进入其 `ios/` 目录下的宿主 `.xcodeproj` / `.xcworkspace` 执行。

### Step 2 — 选型

按第 3 节决策。用户明确指定时以用户为准；没有 Podfile 且用户不想引入 CocoaPods 时，优先 SPM。

### Step 3 — 安装依赖

- **CocoaPods**：编辑 `Podfile`（不要重写整个文件），在正确 target 内加入 `pod 'RixEngineAds'`；执行 `pod install --repo-update`；之后用 `.xcworkspace` 打开/构建。
- **SPM + Xcode 工程**：优先运行 `ruby .agents/skills/rixengine-ads-ios-integration/scripts/add_spm_dependency.rb --project <x.xcodeproj> --target <target>`；没有 Ruby/xcodeproj 时，给出 Xcode UI 的精确步骤并让用户操作。
- **SPM + Package.swift 宿主**：在 `dependencies` 加包，在 target 加 `.product(name: "RixEngineAds", package: "rixengine-ios-sdk")`。
- **手动 xcframework**：拷贝 `Sources/AlxAds.xcframework` 到宿主工程，运行 `ruby .agents/skills/rixengine-ads-ios-integration/scripts/add_xcframework.rb` 或按 Xcode 步骤设为 **Embed & Sign**。

详细命令、升级/迁移、重复集成清理：读 `references/integration-methods.md`。

### Step 4 — 工程配置

1. iOS Deployment Target ≥ **15.0**，Xcode ≥ **16.0**（SPM 集成同样要求）。
2. Objective-C 或混编工程：`OTHER_LDFLAGS` 加 `-ObjC`；ObjC 文件用 `#import <AlxAds/AlxAds-Swift.h>`。
3. `Info.plist`：
   - 如果 App 会请求 ATT，必须添加 `NSUserTrackingUsageDescription`。
   - 合并 `SKAdNetworkItems`；`LSApplicationQueriesSchemes` 按需（国内电商/应用跳转）。
   - 聚合 AdMob 时加 `GADApplicationIdentifier`。
   - 可选 `RixEngineHost`；未配置时 SDK 可能回退到 Demo 测试域名。
   可运行 `python3 .agents/skills/rixengine-ads-ios-integration/scripts/merge_info_plist.py --plist <Info.plist> --write` 幂等合并；若 Xcode 16 工程使用 `GENERATE_INFOPLIST_FILE = YES` 且磁盘尚无 `Info.plist`，可加 `--create` 生成并在 Build Settings 中设置 `INFOPLIST_FILE`。
4. 不要同时保留手动嵌入的 `AlxAds.xcframework` 与 Pod/SPM 依赖。

隐私、ATT、SKAdNetwork 细节：读 `references/privacy.md`。

### Step 5 — 初始化 SDK

在首帧后主线程初始化；完整模板见 `references/sdk-api.md`（若需集中管理凭证与广告位常量，可参考 `assets/RixAdsConfig.swift` 或 `assets/RixAdsConfig.h/.m`）：

```swift
import AlxAds

DispatchQueue.main.async {
    AlxSdk.initializeSDK(token: "YOUR_TOKEN", sid: "YOUR_SID", appId: "YOUR_APP_ID")
    #if DEBUG
    AlxSdk.setHost(hostUrl: "https://your-test-host/rtb")
    AlxSdk.setDebug(true)
    #endif
    // 按 CMP/地区设置 GDPR/CCPA/COPPA
}
```

Objective-C：

```objc
#import <AlxAds/AlxAds-Swift.h>

[AlxSdk initializeSDKWithToken:@"YOUR_TOKEN" sid:@"YOUR_SID" appId:@"YOUR_APP_ID"];
```

检查点：初始化只执行一次；`AlxSdk.isSDKInit()` 为 `true`；日志中出现 SDK 版本。聚合适配器会自行初始化时，避免与宿主初始化使用不同凭证。

### Step 6 — 接入广告位

按用户需要的格式读 `references/ad-formats.md`，复制最小可用实现并适配宿主架构：

- 开屏 `AlxSplashAd`
- 插屏 `AlxInterstitialAd`
- 激励视频 `AlxRewardVideoAd`（**奖励必须在 `rewardVideoAdReward` 回调发放**）
- Banner `AlxBannerAdView`（`rootViewController`、`refreshInterval`、离开页面 `destroy()`）
- 原生 `AlxNativeAdLoader` + `AlxMediaView` + `registerView(...)`

生命周期的通用规则：预加载、只展示一次、`isReady()` 后再展示、强引用广告对象、主线程 UI、页面销毁时 `destroy()`。

### Step 7 — 聚合适配（如需要）

按平台读 `references/mediation.md`。核心步骤：引入第三方 SDK → 把对应语言的适配器源码加入 host target → 在聚合后台配置自定义网络/自定义事件类名与参数（`appid`/`sid`/`token`/`unitid`）→ 构建验证。

**不要**同时把同一平台的 Swift 与 ObjC 适配器加入同一个 target（运行时类名相同）。

### Step 8 — 验收

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/verify_integration.py --root <宿主工程根目录>
```

然后构建：

```bash
xcodebuild -workspace <App.xcworkspace> -scheme <Scheme> \
  -configuration Debug -sdk iphonesimulator \
  -destination 'generic/platform=iOS Simulator' \
  CODE_SIGNING_ALLOWED=NO build
```

验收标准：`verify_integration.py` 无 error；构建成功；初始化日志/`isSDKInit()` 通过；有真实广告位时至少一次加载成功（无填充需单独说明）。详细命令与真机/模拟器注意事项：`references/verification.md`。

### Step 9 — 交付报告

给用户一份简短报告，必须包含：

- 集成方式与版本（`RixEngineAds 2.3.0`，CocoaPods/SPM/手动）
- 改了哪些文件（按路径列出）
- 需要用户补的凭证/广告位/后台配置
- 构建命令与结果
- `verify_integration.py` 结果
- 未验证项（例如没有真实广告位、没有聚合后台账号）

## 3. 集成方式决策

| 宿主现状 | 推荐 | 理由 |
| --- | --- | --- |
| 已有 `Podfile` | CocoaPods | 改动最小、可脚本化、与现有依赖一致 |
| 纯 SPM / 只有 `Package.swift` | SPM | 不引入 CocoaPods |
| Xcode 工程且无 Podfile，用户不想引入 Pods | SPM（脚本或 Xcode UI） | 官方推荐，零第三方依赖 |
| 用户明确要手动/离线交付 | 手动 xcframework | 需 Embed & Sign，注意不要与 Pod/SPM 混用 |
| 已有旧版 `AlxAds` | 先清理旧集成，再升级 | 避免重复 framework |

## 4. 关键事实（先记住，少踩坑）

- **包名 vs 模块名**：Pod/SPM 产品名是 `RixEngineAds`，代码里 `import AlxAds`；ObjC 导入 `<AlxAds/AlxAds-Swift.h>`。
- **版本**：SDK `2.3.0`，iOS 15+，Xcode 16+，Swift 5+；Pod 可用 `~> 2.3.0` 或 Git tag `2.3.0`。
- **SPM 仓库**：`https://github.com/rixenginesdk/RixEngine-iOS-SDK.git`，产品选 `RixEngineAds`。
- **CocoaPods**：需 `use_frameworks!`；Trunk 不可用时用 `:git => ..., :tag => '2.3.0'`。
- **手动**：`Sources/AlxAds.xcframework`，General → Frameworks → **Embed & Sign**。
- **初始化**：主线程；首帧后；只一次。
- **旧竞价 API**：新代码不要再用 `reportBiddingUrl()` / `reportChargingUrl()`；用 `reportBiddingWin(extra:)` / `reportBiddingImpression(extra:)` / `reportBiddingLoss(extra:)`。Demo 里的旧调用仅用于兼容展示。
- **适配器类名**：AdMob `AlxAdmob*Adapter`，MAX `AlxMaxMediationAdapter`，TopOn `AlxTopOn*Adapter`，LevelPlay `ISAlxCustom*`。

## 5. 参考文件（按需读取，不要一次全读）

| 场景 | 文件 |
| --- | --- |
| 完整分步流程、提问模板、交付模板 | `references/workflow.md` |
| CocoaPods/SPM/手动集成的精确命令与迁移 | `references/integration-methods.md` |
| 初始化、配置、隐私 API、竞价 API | `references/sdk-api.md` |
| 五种广告格式的 Swift/ObjC 实现 | `references/ad-formats.md` |
| AdMob/GAM、MAX、TopOn、LevelPlay 适配 | `references/mediation.md` |
| Info.plist、ATT、SKAdNetwork、合规 | `references/privacy.md` |
| 编译/运行问题排查 | `references/troubleshooting.md` |
| 构建、静态验收、冒烟测试 | `references/verification.md` |
| 侦察/校验/改工程/合并 plist 脚本 | `scripts/` |
| Info.plist 片段、配置模板 | `assets/` |

## 6. 常见错误（先查这里再问用户）

- `No such module 'AlxAds'`：包没加进 target、产品名选错、或用了 `.xcworkspace` 之外的工程；SPM 选的是 `RixEngineAds`，代码仍 `import AlxAds`。
- `'AlxAds-Swift.h' file not found`：ObjC 未用 `use_frameworks!`/未加 `-ObjC`，或 import 写法错；用 `<AlxAds/AlxAds-Swift.h>`。
- `Multiple commands produce .../AlxAds.framework`：同时手动嵌入 + Pod/SPM；删掉一种。
- 编译通过但广告不展示：没有 `rootViewController`、广告对象被释放、没加到视图层级、没等 `isReady()`、在后台线程展示。
- 激励视频不发奖：在 close 里发奖；应改为 `rewardVideoAdReward`。
- 聚合无填充/找不到 adapter：类名、参数 JSON、后台自定义网络配置、`-ObjC`、第三方 SDK 版本不匹配。
- 启动白屏/卡顿：在 `didFinishLaunching` 同步初始化；改为首帧后异步。
- Release 连到测试环境：`setHost` 没包 `#if DEBUG`。

更完整的症状 → 原因 → 修复见 `references/troubleshooting.md`。

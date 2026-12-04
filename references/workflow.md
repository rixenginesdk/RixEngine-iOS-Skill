# 集成工作流与交付模板

本文是 `SKILL.md` 的展开版。用于需要完整执行细节、或工程情况复杂（老工程、已有广告 SDK、混编、聚合）时阅读。

## 1. 预检：先保证可回滚

在宿主工程根目录执行：

```bash
git status --short
git rev-parse --show-toplevel
python3 .agents/skills/rixengine-ads-ios-integration/scripts/detect_ios_project.py --root .
```

要求：

- 记录当前未提交改动；不要回滚用户已有改动。
- 若工程不在 Git 下，改 `project.pbxproj` / `Podfile` / `Info.plist` 前手动备份。
- 确认宿主目录不是 SDK 仓库本身。若用户就在 SDK 仓库里集成 Demo，先确认是 `Examples/` 下的示例工程。

## 2. 侦察输出怎么读

`detect_ios_project.py` 会给出：

| 字段 | 你要做的判断 |
| --- | --- |
| `project` / `workspace` | 构建时优先用 workspace（有 Pods 时必须用 workspace） |
| `targets` | 找到主 App target；不要给测试 target/Extension 加广告依赖 |
| `deployment_target` | < 15.0 时先升级 target，或明确告知用户 SDK 不支持 |
| `integrations` | `cocoapods` / `spm` / `manual`；出现多个就是重复集成风险 |
| `alxads_references` | 已存在的 `AlxAds` framework、包引用、Pod |
| `plist` | ATT 文案、SKAdNetwork、RixEngineHost、GADApplicationIdentifier |
| `adapters` | 已引入哪些聚合适配器、是否 Swift/ObjC 混用 |
| `recommended` | 脚本建议，最终由你结合用户偏好决定 |

如果脚本无法识别 target（例如工程由 Tuist/XcodeGen 生成），不要猜：读生成配置（`Project.swift`、`project.yml`）或让用户给出 target/scheme。

## 3. 计划：先给用户一个 5 行方案

在改文件前，用 5 行说明：

```text
集成方式：CocoaPods（RixEngineAds 2.3.0）
改动：Podfile、Info.plist、AppDelegate.swift、RewardedViewController.swift
需要你补：token/sid/appId、激励视频广告位 ID
验证：pod install + xcodebuild + verify_integration.py
风险：无（当前没有旧版 AlxAds）
```

除非缺少关键信息会导致无法继续（例如用户拒绝指定集成方式、工程有多个 App target 且无法判断），否则不要停下来等回复；可以先做无凭证也能完成的部分。

## 4. 安装依赖（详见 `integration-methods.md`）

执行顺序：

1. 先清理旧集成（如果 `integrations` 有多个）。
2. 按选型添加依赖。
3. 解析依赖（`pod install` / `xcodebuild -resolvePackageDependencies` / Xcode 添加包）。
4. 立即做一次“空壳构建”验证依赖本身可用，再写业务代码。这样能把“依赖没装好”和“代码写错”分开。

## 5. 工程配置

### 5.1 Deployment Target

- 所有相关 target（App、Extension 若链接 SDK）≥ iOS 15.0。
- Podfile 中 `platform :ios, '15.0'`。
- Xcode：Build Settings → Deployment → iOS Deployment Target。

### 5.2 Objective-C 设置

- `OTHER_LDFLAGS` 加 `-ObjC`（Build Settings 里写 `$(inherited) -ObjC`）。
- 每个使用 SDK 的 `.m` 文件：`#import <AlxAds/AlxAds-Swift.h>`。
- 如果桥接头文件方式：在 Bridging Header 中 `#import <AlxAds/AlxAds-Swift.h>`。
- 不要 import `<AlxAds/AlxAds.h>` 后期待看到 Swift 类；它只暴露版本符号。

### 5.3 Info.plist

最小集合：

```xml
<key>NSUserTrackingUsageDescription</key>
<string>用于向你提供更相关的广告并衡量广告效果。</string>
```

按需合并：

- `SKAdNetworkItems`：用 `assets/Info.plist.fragment.plist` 的列表做基线，合并去重；各广告网络会持续更新，发布前让用户确认。
- `LSApplicationQueriesSchemes`：国内电商/应用跳转广告需要；模板里是 Demo 的基线，可按实际联盟要求增删。
- `RixEngineHost`：自定义服务端地址；与 `AlxSdk.setHost` 二选一即可，不要写错域名。
- `GADApplicationIdentifier`：仅接入 AdMob/GAM 时需要。

推荐用脚本幂等合并，避免手写 XML 破坏 plist：

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/merge_info_plist.py --plist <path>/Info.plist --write
```

脚本会保留已有值，不覆盖用户配置；`--force` 才覆盖标量。如果宿主是 Xcode 16 新建工程且启用了 `GENERATE_INFOPLIST_FILE = YES`（磁盘尚无 `Info.plist`），可加 `--create` 生成部分 `Info.plist`（用于 `SKAdNetworkItems` 等数组键），并在 Target Build Settings 中设置 `INFOPLIST_FILE` 指向该文件。

## 6. 初始化

### 6.1 位置

- SwiftUI：`@main App` 的 `init` 里不要同步初始化；用 `.task` 或 `onAppear` 后异步。
- UIKit + SceneDelegate：`scene(_:willConnectTo:options:)` 创建 window 后异步初始化，或 `AppDelegate` 首帧后。
- 不要在 `didFinishLaunching` 里同步做网络/缓存初始化，避免白屏。

### 6.2 幂等

```swift
guard !AlxSdk.isSDKInit() else { return }
AlxSdk.initializeSDK(...)
```

聚合适配器也可能初始化 SDK；如果宿主同时使用直投和聚合，确保凭证一致，并把初始化集中到一个 `RixAdsBootstrap`。不要在多个页面重复 `initializeSDK`。

### 6.3 隐私参数

- GDPR：从 CMP 读取 `IABTCF_gdprApplies` / `IABTCF_TCString`，调用 `setGDPRConsent` / `setGDPRConsentMessage`。
- CCPA：`setCCPA("1")` 表示 Do Not Sell。
- COPPA：面向儿童时 `setCOPPAConsent(true)`。
- 这些 API 在初始化前后都可调用；但要在首次广告请求前完成。

## 7. 广告位实现

读 `ad-formats.md` 对应章节。实现时坚持：

- 一个广告对象只展示一次；展示后重新 `loadAd`。
- `showAd` 前必须 `isReady()`；未 ready 时给用户提示或跳过，不要强行展示。
- 广告对象用属性强引用；局部变量会在回调前释放。
- Banner 必须设置 `rootViewController`，加入视图层级，并在页面销毁时 `destroy()`。
- 原生广告 `registerView` 的 `container` 必须包含所有 `clickableViews`；`closeView` 用于关闭。
- 激励视频奖励在 `rewardVideoAdReward` 发放，不能在 close/impression 发放。
- 回调线程以主线程为主；不确定时 `DispatchQueue.main.async` 包 UI 操作。

## 8. 聚合

读 `mediation.md`。顺序：

1. 先让第三方聚合 SDK 在宿主跑通（初始化、测试广告位）。
2. 再加 Alx 适配器源码。
3. 再在聚合后台配置自定义网络/自定义事件（类名、参数、ad unit 映射）。
4. 最后用聚合的测试模式验证。

没有聚合后台权限时，明确告诉用户“代码侧已就绪，后台配置需你完成”，不要声称聚合已跑通。

## 9. 验收

### 9.1 静态验收

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/verify_integration.py --root .
```

必须无 error。warning 逐条判断：ATT 文案、SKAdNetwork、`-ObjC`、旧竞价 API、占位符。

### 9.2 编译

有 workspace 用 workspace：

```bash
xcodebuild -workspace <App.xcworkspace> -scheme <Scheme> \
  -configuration Debug -sdk iphonesimulator \
  -destination 'generic/platform=iOS Simulator' \
  CODE_SIGNING_ALLOWED=NO build
```

无 Pods 可用 `-project`。如果用户的 scheme 需要签名/真机，先用模拟器编译验证代码，再让用户跑真机。

### 9.3 运行

- 启动日志确认 SDK 版本、host、`isSDKInit()`。
- 有真实广告位：依次点“加载/展示”，确认回调链路。
- 无真实广告位：不要伪造；标记为“待广告位验证”。
- 首次冷启动可能受 ATT 弹窗影响；在 ATT 回调后再初始化或确保请求发生在授权之后（按产品策略）。

## 10. 交付模板

```markdown
## RixEngine Ads 集成结果

- SDK：RixEngineAds 2.3.0（模块 AlxAds）
- 集成方式：CocoaPods / SPM / 手动
- 宿主：<AppName>（target <Target>，iOS <version>）

### 已改动
- `Podfile`：新增 `pod 'RixEngineAds', '~> 2.3.0'`
- `Info.plist`：ATT 文案、SKAdNetworkItems、RixEngineHost
- `AppDelegate.swift`：首帧后初始化
- `RewardedViewController.swift`：激励视频加载/展示/发奖

### 待你补充
- token / sid / appId（当前为 YOUR_* 占位）
- 激励视频广告位 ID
- AdMob 后台自定义事件参数

### 验证
- `pod install`：成功
- `xcodebuild ... build`：成功（exit 0）
- `verify_integration.py`：0 error / N warning
- 运行：SDK 初始化日志正常；广告加载【成功 / 无填充 / 待广告位】

### 未验证
- 真机 ATT 授权后的填充率
- 聚合后台配置
```

## 11. 回滚

如果集成导致工程无法构建且短时间无法修复：

- CocoaPods：`pod deintegrate` 后恢复 `Podfile`/`.xcworkspace`。
- SPM：删除 package reference 与 product dependency（或恢复 `project.pbxproj` 备份）。
- 手动：移除 xcframework reference 与 Embed 阶段。
- 恢复 `Info.plist` / 源码改动。

不要用“删除整个工程文件”的方式回滚；按最小改动逆序撤销。

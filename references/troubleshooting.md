# 排查手册：症状 → 原因 → 修复

## 0. 先收集信息

让用户提供：

- `AlxSdk.getSDKVersion()`、`AlxSdk.getRixEngineHost()`、`AlxSdk.isSDKInit()`
- 集成方式（Pod/SPM/手动）与版本
- 广告位 ID、广告格式、设备/系统、是否测试设备
- 完整错误：`NSError.domain` / `code` / `localizedDescription`
- Xcode 报错原文（前后各 20 行）与构建命令
- 如果是聚合：平台、适配器语言、后台自定义网络参数（脱敏 token）

不要凭“No fill”直接判断 SDK 坏了。

---

## 1. 构建/链接

### `No such module 'AlxAds'`

| 原因 | 修复 |
| --- | --- |
| 包/ Pod 没加到当前 target | 检查 target 的 Frameworks / Podfile target 块 |
| 只加了 `RixEngineAds` 包但没链接 product | Xcode：Target → Frameworks, Libraries, and Embedded Content 加 `RixEngineAds` |
| 用了 `.xcodeproj` 但工程有 Pods | 改用 `.xcworkspace` |
| SPM 包解析失败 | `xcodebuild -resolvePackageDependencies`，清 DerivedData / Reset Package Caches |
| 模块名写错 | 是 `import AlxAds`，不是 `import RixEngineAds` |

### `'AlxAds-Swift.h' file not found`

- ObjC 文件 import 写成 `#import <AlxAds/AlxAds-Swift.h>`。
- CocoaPods 需要 `use_frameworks!`。
- 混编工程在 Bridging Header 中也用同样的尖括号导入。
- 确认当前 target 能链接到 `AlxAds.framework`（不是只在 Project 里）。

### `Multiple commands produce .../AlxAds.framework`

同时存在手动嵌入 + Pod/SPM。二选一：

- 保留 Pod/SPM：删除手动 `AlxAds.xcframework` 的 file reference、Link、Embed 阶段。
- 保留手动：删除 Pod/SPM 依赖并 `pod deintegrate`。

### `Undefined symbols ... _OBJC_CLASS_$_Alx...`

- ObjC/混编工程没加 `-ObjC`。
- 适配器源码没加入 target。
- 静态/动态链接配置混乱；确认没有同时保留多个 `AlxAds.framework` 副本。

### `dyld: Library not loaded: @rpath/AlxAds.framework/AlxAds`

手动集成只加了 Link，没有 **Embed & Sign**。Target → General → Frameworks → Embed & Sign；或在 Embed Frameworks 阶段勾选 Code Sign On Copy。

### SPM：`no library for this platform was found in .../AlxAds.xcframework`

在 macOS 目标构建了 iOS-only 包。选择 iOS destination/scheme；不要用默认 `swift build`（macOS）验证。

### CocoaPods：`Error in the HTTP2 framing layer`

```bash
pod cache clean RixEngineAds --all
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.version GIT_CONFIG_VALUE_0=HTTP/1.1 pod install --repo-update
```

### CocoaPods：Trunk 不可用 / 版本找不到

改用 Git tag：

```ruby
pod 'RixEngineAds', :git => 'https://github.com/rixenginesdk/RixEngine-iOS-SDK.git', :tag => '2.3.0'
```

---

## 2. 初始化/启动

### 启动白屏、卡顿

- 在 `didFinishLaunching` 同步初始化，或同步等待网络。
- 改为首帧后 `DispatchQueue.main.async`；不要在初始化里做重 IO。
- 开屏别阻塞：设置超时，失败直接进 App。

### `sdk is not initialized` / 广告请求立即失败

- 广告请求早于 `initializeSDK`；把请求放到初始化完成之后。
- 聚合适配器初始化失败（参数缺失/错误），宿主直接请求了广告。
- 检查 `AlxSdk.isSDKInit()`。

### 初始化日志 host 是 Demo 地址

- 没有调用 `setHost`，Info.plist 也没有 `RixEngineHost`，或 Release 里 `#if DEBUG` 把 `setHost` 编译掉了。
- 生产环境显式设置 host 或 Info.plist，并在启动日志确认 `AlxSdk.getRixEngineHost()`。

### 重复初始化/状态异常

- 多个页面/工具类都调用了 `initializeSDK`。
- 聚合适配器与宿主各初始化一次，且参数不同。
- 统一到一个 bootstrap，并用 `isSDKInit()` 保护。

---

## 3. 广告加载/展示

### 加载失败（有错误回调）

按错误 `domain/code/description` 分类：

- 参数错误：广告位 ID 为空/错误、appId/token 不匹配。
- 网络错误：弱网、DNS、代理；重试 1–2 次，指数退避。
- 服务端 no fill：不是 SDK 错误，见下。

### No fill / 一直加载不到

- 新建广告位尚未起量；换测试广告位或稍后重试。
- 地区/账号无需求；用测试设备白名单 + 测试模式。
- 广告位 ID 与格式不匹配（用插屏 ID 请求激励视频等）。
- 聚合后台 instance 没绑定 `unitid`，或自定义网络未启用。
- 频控：短时间请求过多被限流。

### 加载成功但不展示

| 格式 | 检查 |
| --- | --- |
| 插屏/激励 | `showAd` 前 `isReady()`？是否在后台线程/不可见 VC 上展示？ |
| 插屏/激励 | 广告对象是否被释放（局部变量）？ |
| Banner | 是否 addSubview？是否有宽/高约束？`rootViewController` 是否 nil？ |
| Banner | `refreshInterval` 是否非法（1–29）？ |
| 原生 | `registerView` 是否在 addSubview 之后？`clickableViews` 是否都在 container 内？ |
| 开屏 | window 是否可见？是否在 viewDidLoad 就 show？ |

### 展示后黑屏/白屏

- 开屏：window 尚未 makeKeyAndVisible；改用 `showAd(inWindow:)` 并确保 window 已可见。
- 插屏/激励：presenting VC 正在转场/已释放；换一个稳定的 top VC。
- WebView 素材渲染失败：看 `*RenderFail` 回调与网络。

### 激励视频不发奖 / 重复发奖

- 发奖位置错：必须在 `rewardVideoAdReward`，不能在 `close`。
- 重复发奖：加 `didReward` 标记；服务端场景用订单号/幂等键。
- 用户没看完：没有 reward 回调就不发。

### Banner 离开页面还在刷新/内存增长

- `viewWillDisappear` 或 `deinit` 调 `destroy()`。
- 复用页面时重新创建 banner，不要反复 `loadAd` 同一个已销毁对象。

---

## 4. 竞价/上报

### 数据重复或竞价异常

- 同时调用旧 API `reportBiddingUrl()` / `reportChargingUrl()` 与新 API。
- 聚合适配器已经上报，宿主又调用一次。
- 在加载成功时调用 `reportBiddingImpression`（应在曝光时）。

### 新 API 不生效

- 广告对象不是当前加载成功的那个实例。
- `extra` 的 key 用了 URL 宏字符串（`"${WIN_PRICE}"`）而不是 `AlxAdConstant.KEY.*`。
- 值不是数值/数值字符串，或宏缺失；缺失会保留宏名交后台处理。

---

## 5. 聚合

### 找不到 adapter / adapter 未初始化

- 类名与后台配置不一致（AdMob/MAX/TopOn/LevelPlay 类名见 `mediation.md`）。
- 适配器源码没加入 App target。
- ObjC/混编没加 `-ObjC`。
- 参数 key 拼错（`appid` 不是 `appId`；`unitid` 不是 `unitId`）。
- `isdebug` 传了 Bool 而不是字符串（部分适配器按 String 解析）。
- TopOn Swift 类名带模块前缀，后台需要短名；运行 Debug helper 确认。
- 第三方 SDK 版本与适配器不兼容；按 Demo 矩阵回退验证。

### 适配器编译报错

- 第三方 SDK 未加入 / 版本 API 变化。
- Swift 与 ObjC 适配器同时加入，类名冲突。
- TopOn 6.4.x 与 6.5.x 目录混用。
- MAX/AdMob 的 Swift 适配器需要对应 SDK 的模块名；确认 `import` 能解析。

### 聚合有填充但 Rix 无上报

- 后台 instance 的 `unitid` 不是 Rix 广告位。
- 自定义网络参数 `appid/sid/token` 与 Rix 账号不匹配。
- 适配器初始化失败但聚合继续请求；看聚合 debugger 的 network init 状态。

---

## 6. 审核/合规

### App Store 拒绝：ATT/隐私

- 缺少 `NSUserTrackingUsageDescription` 或文案不说明用途。
- 使用了 IDFA 但营养标签未声明追踪。
- 请求 ATT 前就使用了 IDFA（系统会返回全 0）。
- 隐私政策未覆盖广告/第三方数据共享。

### 审核拒绝：广告内容/关闭按钮

- 开屏无法关闭 / 关闭按钮过小。
- 原生广告没有“广告”标识。
- 插屏遮挡系统弹窗/支付。
- 激励视频奖励描述与实际不符。

### SKAdNetwork 不生效

- 列表缺失对应网络 ID；合并 `assets/Info.plist.fragment.plist` 并更新。
- 使用了 ATT 拒绝后的 IDFA；SKAdNetwork 仍应工作，但归因窗口/回传延迟。
- 测试环境不等于生产归因。

---

## 7. 回滚与隔离

排查时用“最小复现”：

1. 新建空 App，只集成 SDK + 一个广告位。
2. 用 Demo 的测试凭证/测试广告位验证。
3. 逐步加回宿主代码/聚合，定位冲突点。

如果怀疑工程配置损坏：

- 恢复 `project.pbxproj.bak-*` 备份；
- `pod deintegrate` 后重装；
- 清 DerivedData / SPM 缓存。

不要在生产工程上反复“删了重装”而不备份。

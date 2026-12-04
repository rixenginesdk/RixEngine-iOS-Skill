# 聚合平台适配：AdMob/GAM、AppLovin MAX、TopOn、Unity LevelPlay

RixEngine 的聚合适配器以**源码**形式放在 SDK 仓库：

```text
Sources/custom_adapter/
├── AdmobAdapter/{Swift,Objc}/
├── MaxAdapter/{Swift,Objc}/
├── TopOnAdapter/Swift/{6.4.x,6.5.x}/ 与 Objc/6.5.x/
└── UnityLevelPlayAdapter/{Swift,Objc}/
```

它们**不在** Pod/SPM 包里，需要把对应语言目录加入宿主 App target 编译。

## 0. 通用规则

1. 同一聚合平台**只加一种语言**的适配器；Swift 与 ObjC 适配器导出相同运行时类名，同时加入会重复符号/行为不确定。
2. 先让聚合平台 SDK 自身跑通，再加适配器；否则无法区分“聚合没配好”和“适配器没编译”。
3. 适配器会在初始化时调用 `AlxSdk.initializeSDK`；如果宿主也直接初始化，确保 `appid/sid/token` 完全一致。
4. 适配器参数通常是：`appid`、`sid`、`token`、`unitid`、`isdebug`（按平台放在不同位置）。
5. 适配器只负责“聚合 ↔ RixEngine”的桥接；广告位映射、自定义网络、测试模式都要在聚合后台配置。
6. 加完源码后，ObjC/混编工程确认 `OTHER_LDFLAGS` 含 `-ObjC`。
7. 版本矩阵是 Demo 验证组合，不是硬性最低版本；升级第三方 SDK 后必须重新编译验证。

## 1. 版本矩阵（Demo 验证）

| 聚合平台 | 第三方 SDK（Demo） | 适配器目录 | 适配器类名前缀 |
| --- | --- | --- | --- |
| Google AdMob / GAM | `Google-Mobile-Ads-SDK 12.6.0`（GAM 同源） | `AdmobAdapter/Swift` 或 `Objc` | `AlxAdmob*Adapter` |
| AppLovin MAX | `AppLovinSDK 13.6.4` | `MaxAdapter/Swift` 或 `Objc` | `AlxMaxMediationAdapter` |
| TopOn | `TPNiOS 6.5.83`（Podfile `~> 6.5.34`） | `TopOnAdapter/Swift/6.5.x` 或 `Objc/6.5.x` | `AlxTopOn*` |
| Unity LevelPlay | `IronSourceSDK 9.6.0.0` | `UnityLevelPlayAdapter/Swift` 或 `Objc` | `ISAlxCustom*` |

适配器源码内部版本号：AdMob/MAX/TopOn/LevelPlay 均为 `2.2.0`。SDK 版本是 `2.3.0`；两者不是同一个版本号。

---

## 2. Google AdMob / GAM

### 2.1 准备

- 引入 `Google-Mobile-Ads-SDK`（CocoaPods 或 SPM）。
- `Info.plist` 加 `GADApplicationIdentifier`（AdMob App ID）。
- 把 `Sources/custom_adapter/AdmobAdapter/Swift/`（或 `Objc/`）加入 App target。

### 2.2 自定义事件类名

| 广告格式 | 类名 |
| --- | --- |
| Banner | `AlxAdmobBannerAdapter` |
| 插屏 | `AlxAdmobInterstitialAdapter` |
| 激励视频 | `AlxAdmobRewardVideoAdapter` |
| 原生 | `AlxAdmobNativeAdapter` |
| 开屏 / App Open | `AlxAdmobSplashAdapter` |

在 AdMob 后台创建 **Custom Event**（或 GAM 的 custom event），Class Name 填上表对应类名。

### 2.3 参数（Parameter）

AdMob 的自定义事件有一个 **Parameter** 字段，适配器按 JSON 解析：

```json
{
  "appid": "YOUR_APP_ID",
  "sid": "YOUR_SID",
  "token": "YOUR_TOKEN",
  "unitid": "YOUR_RIX_AD_UNIT_ID",
  "isdebug": "true",
  "autoCloseOnFinish": false
}
```

说明：

- `unitid` 是 RixEngine 的广告位 ID，不是 AdMob 的 ad unit ID。
- `isdebug` 是字符串 `"true"`/`"false"`（适配器按 String 解析）。
- `autoCloseOnFinish` 只对开屏/App Open 生效，可省略。
- `parameter` 不是 JSON 对象，而是这个 JSON 字符串；确认后台没有转义/换行错误。

### 2.4 验证

- 启动后 AdMob 初始化日志里能看到 adapter 状态。
- 用 AdMob 测试广告位 + 测试设备；无填充先查 AdMob 后台的自定义事件映射。
- 报错 `The parameter field is not found` → Parameter 为空或不是字符串。
- 报错 `unitid is empty` → JSON 解析成功但 `unitid` 缺失。

---

## 3. AppLovin MAX

### 3.1 准备

- 引入 `AppLovinSDK`。
- 把 `Sources/custom_adapter/MaxAdapter/Swift/`（或 `Objc/`）加入 App target。
- MAX 后台创建 **Custom Network**，Adapter Class 填 `AlxMaxMediationAdapter`。

### 3.2 参数

MAX 自定义网络的 **Custom Parameters**：

```json
{
  "appid": "YOUR_APP_ID",
  "sid": "YOUR_SID",
  "token": "YOUR_TOKEN",
  "isdebug": "true"
}
```

- 适配器从 `parameters.customParameters` 读取，不是服务端参数。
- 广告位 ID：MAX 的 **Placement ID** 直接填 RixEngine 的广告位 ID；适配器用 `thirdPartyAdPlacementIdentifier` 作为 `unitid`。
- 支持 Banner、插屏、激励视频、原生、App Open。
- 适配器会读取 MAX 的隐私设置（consent/Do Not Sell）并同步给 Rix SDK；宿主不要再用冲突的值覆盖。

### 3.3 验证

- MAX Mediation Debugger 中能看到 `AlxMaxMediationAdapter` 初始化状态。
- 测试广告位用 MAX 的 Test Mode。
- 常见错误：Custom Network 的 adapter class 写成 Swift 模块前缀（`YourApp.AlxMaxMediationAdapter`）；多数情况填短类名 `AlxMaxMediationAdapter`。

---

## 4. TopOn（AnyThink）

### 4.1 准备

- 引入 `TPNiOS`（6.5.x；Demo 用 6.5.83）。
- 把整个 `Sources/custom_adapter/TopOnAdapter/Swift/6.5.x/` 或 `Objc/6.5.x/` 加入 target。
- Swift 版本包含 `AlxTopOnAdapters-Bridging.h`；如果 TopOn 通过类名字符串找不到 Swift 适配器，按该头文件补桥接声明，或改用 ObjC 适配器。
- 6.4.x 只有 Swift 目录；6.5.x 有 Swift/ObjC。不要混用版本目录。

### 4.2 自定义网络类名

| 用途 | 类名 |
| --- | --- |
| 初始化 | `AlxTopOnInitAdapter` |
| Banner | `AlxTopOnBannerAdapter` |
| 插屏 | `AlxTopOnInterstitialAdapter` |
| 激励视频 | `AlxTopOnRewardVideoAdapter` |
| 原生 | `AlxTopOnNativeAdapter` |
| 开屏 | `AlxTopOnSplashAdapter` |

TopOn 6.5.x 新架构下，adapter 实例由 TopOn SDK 创建，不需要自定义 init 方法。

### 4.3 参数

- **App 级 / 初始化参数**（custom network server content）：
  ```json
  {"appid":"YOUR_APP_ID","sid":"YOUR_SID","token":"YOUR_TOKEN","isdebug":"true"}
  ```
- **广告位级**：`unitid`（兼容 `slot_id`）填 RixEngine 广告位 ID；适配器优先 `unitid`，为空回退 `slot_id`。
- 竞价底价可从 TopOn 的 `p_bidfloor` / `bidfloor` 传入；没有则不要硬编码。

### 4.4 类名排查

Swift 模块会改变类名（如 `YourApp.AlxTopOnBannerAdapter`），TopOn 后台通常需要短类名。适配器已经用 `@objc(AlxTopOnBannerAdapter)` 暴露短名；如果后台仍找不到，运行 `AlxTopOnDebugHelper.verifyAdapterClassNames()`（Debug）查看 `NSClassFromString` 结果，或改用 ObjC 适配器。

---

## 5. Unity LevelPlay（IronSource）

### 5.1 准备

- 引入 `IronSourceSDK`（Demo 9.6.0.0）。
- 把 `Sources/custom_adapter/UnityLevelPlayAdapter/Swift/`（或 `Objc/`）加入 target。
- LevelPlay 后台创建 **Custom Network**，网络名使用 `RixEngine`（见 `AlxLevelPlayMetaInfo.NETWORK_NAME`）。

### 5.2 类名

| 用途 | 类名 |
| --- | --- |
| 基础/初始化 | `ISAlxCustomAdapter` |
| Banner | `ISAlxCustomBanner` |
| 插屏 | `ISAlxCustomInterstitial` |
| 激励视频 | `ISAlxCustomRewardedVideo` |

### 5.3 参数

- App 级（custom network configuration）：
  ```json
  {"appid":"YOUR_APP_ID","sid":"YOUR_SID","token":"YOUR_TOKEN"}
  ```
- 广告位级：`unitid` = RixEngine 广告位 ID。
- 适配器在 `ISAlxCustomAdapter.init(_:delegate:)` 中初始化 Rix SDK；如果宿主已经初始化，参数必须一致。
- 支持的格式取决于 LevelPlay 的自定义 adapter 协议；当前实现提供 Banner、Interstitial、Rewarded Video。

### 5.4 验证

- LevelPlay Integration Test / Mediation Debugger 查看网络初始化状态。
- 确认网络名、实例配置、adapter class 与后台一致。
- 无填充时先检查 LevelPlay 的 instance 是否绑定了 `unitid`。

---

## 6. 适配器集成检查清单

- [ ] 只加入一种语言（Swift 或 ObjC）的适配器。
- [ ] 第三方聚合 SDK 已加入且能独立初始化。
- [ ] 适配器文件已加入 **App target**（不是 test target）。
- [ ] ObjC/混编工程 `OTHER_LDFLAGS` 含 `-ObjC`。
- [ ] 后台自定义网络/自定义事件的类名与源码一致。
- [ ] `appid` / `sid` / `token` 与宿主初始化一致。
- [ ] `unitid` 是 RixEngine 广告位，不是聚合平台的广告位。
- [ ] `isdebug` 类型正确（字符串 `"true"`/`"false"`）。
- [ ] 没有同时保留 Rix 直投与聚合对同一广告对象的重复竞价上报。
- [ ] `xcodebuild` 通过。

# 隐私、Info.plist 与合规配置

广告 SDK 的合规不是“加一个 ATT 文案”就结束。按宿主 App 的目标市场、是否面向儿童、是否使用 IDFA 逐项确认。

## 1. Info.plist 必选项

### 1.1 ATT 文案

```xml
<key>NSUserTrackingUsageDescription</key>
<string>我们需要你的允许来使用广告标识符（IDFA），以便为你展示更相关的广告并衡量广告效果。</string>
```

- 文案必须说明用途，不能空白或写“测试”。
- 只有调用 `ATTrackingManager.requestTrackingAuthorization` 时才需要；如果完全不请求 ATT，则不需要（但 IDFA 会不可用）。
- 建议在 App 首屏出现后请求，不要在启动瞬间弹；Demo 在 `viewDidAppear` 后延迟 2 秒请求。

```swift
import AppTrackingTransparency
import AdSupport

func requestTrackingIfNeeded() {
    guard #available(iOS 14, *) else { return }
    ATTrackingManager.requestTrackingAuthorization { status in
        switch status {
        case .authorized:
            print("ATT authorized, IDFA=\(ASIdentifierManager.shared().advertisingIdentifier.uuidString)")
        case .denied, .restricted, .notDetermined:
            print("ATT not authorized: \(status.rawValue)")
        @unknown default:
            break
        }
    }
}
```

### 1.2 SKAdNetworkItems

用于广告归因。把 `assets/Info.plist.fragment.plist` 中的 `SKAdNetworkItems` 合并进宿主 Info.plist：

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/merge_info_plist.py --plist <path>/Info.plist --write
```

注意：

- 列表会随广告网络更新；发布前让用户确认是否需要新增。
- 合并时按 `SKAdNetworkIdentifier` 去重，不要产生重复 dict。
- SDK 自身带 `PrivacyInfo.xcprivacy`，但 App 的 `Info.plist` 仍需要 SKAdNetwork 列表。
- Demo 列表中包含一条 `9dv46rzjn9.adattributionkit`（AdAttributionKit）；如果 App Store 校验对非 `.skadnetwork` 后缀有要求，按 Apple 最新规范处理。

### 1.3 LSApplicationQueriesSchemes

国内电商/应用跳转类广告需要。模板来自 Demo，按实际联盟要求增删：

```xml
<key>LSApplicationQueriesSchemes</key>
<array>
  <string>taobao</string>
  <string>tmall</string>
  <string>openapp.jdmobile</string>
  <string>weixin</string>
  ...
</array>
```

不接入对应广告网络时可以不加；加了不会导致审核失败，但会扩大可查询的 App 列表，建议按需。

### 1.4 RixEngineHost（可选）

```xml
<key>RixEngineHost</key>
<string>https://your-host/rtb</string>
```

- 与 `AlxSdk.setHost(hostUrl:)` 二选一；SDK 会读取该键。
- 不要在 Release 使用 Demo 测试域名。
- 如果代码里已经 `setHost`，Info.plist 的值可能被覆盖/覆盖代码值（取决于初始化顺序）；只保留一个来源，避免混淆。

### 1.5 GADApplicationIdentifier（仅 AdMob）

接入 AdMob/GAM 时必须：

```xml
<key>GADApplicationIdentifier</key>
<string>ca-app-pub-xxxxxxxx~yyyyyyyy</string>
```

### 1.6 ATS

不要全局 `NSAllowsArbitraryLoads = true`。如果某些广告素材使用 HTTP：

```xml
<key>NSAppTransportSecurity</key>
<dict>
  <key>NSExceptionDomains</key>
  <dict>
    <key>example-ad-domain.com</key>
    <dict>
      <key>NSExceptionAllowsInsecureHTTPLoads</key>
      <true/>
    </dict>
  </dict>
</dict>
```

优先让广告平台使用 HTTPS；全局关闭 ATS 会带来审核和安全风险。

## 2. 隐私 API

### 2.1 GDPR（EEA/UK）

从 CMP 读取 TCF v2：

```swift
let gdprApplies = UserDefaults.standard.integer(forKey: "IABTCF_gdprApplies") == 1
let tcString = UserDefaults.standard.string(forKey: "IABTCF_TCString") ?? ""

AlxSdk.setGDPRConsent(gdprApplies)
AlxSdk.setGDPRConsentMessage(tcString)
```

- 没有 CMP 时，按产品/法务策略设置；不要默认 `true` 来“提高填充”。
- 用户拒绝后仍可展示非个性化广告，但不要伪造 consent。
- 聚合适配器（AdMob/MAX/TopOn）会读取 `IABTCF_*` 并同步；如果宿主手动设置，保持一致。

### 2.2 CCPA / CPRA（美国）

```swift
AlxSdk.setCCPA("1") // 1 = Do Not Sell/Share；0 = 允许
```

### 2.3 COPPA（儿童）

```swift
AlxSdk.setCOPPAConsent(true)
```

面向儿童/青少年时，除设置 COPPA 外，还要检查广告内容分级、是否允许个性化广告、是否收集精确位置等。

### 2.4 其他扩展参数

`AlxSdk.addExtraParameters(key:value:)` 可传业务侧标识（如 UID2 token）。不要传敏感个人信息（身份证、手机号、精确位置），除非有合法依据和用户同意。

## 3. Apple 隐私清单与营养标签

- SDK 的 `AlxAds.framework/PrivacyInfo.xcprivacy` 已声明其收集的数据类型（广告数据、粗略位置、诊断、崩溃、产品交互等）。
- 宿主 App 仍需自己的 `PrivacyInfo.xcprivacy`（如使用 Required Reason API）以及在 App Store Connect 的隐私营养标签中声明数据收集。
- 第三方聚合 SDK 各自也有隐私清单，需一并保留。
- 如果 App 使用 ATT，营养标签中要声明“用于追踪”。

## 4. 广告合规展示

- 原生广告必须展示“广告”标识和来源（`adLogo` / `adSource` / 自定义 AD 标记），不能伪装成普通内容。
- 开屏广告必须有可关闭入口；`isHideClose` 不要设置为隐藏导致无法关闭。
- 激励视频必须让用户明确知道“看完才发奖”，奖励只在 `rewardVideoAdReward` 发放。
- 插屏不要遮挡系统权限弹窗/支付流程；在自然停顿点展示。
- 不要诱导点击、模拟点击、自动点击。

## 5. 测试设备与发布前检查

- 在 RixEngine 后台把测试设备加入白名单，避免测试流量影响正式数据。
- 发布前确认：
  - `AlxSdk.getRixEngineHost()` 是生产地址；
  - `setDebug` 未在 Release 生效；
  - 测试广告位 / 测试 App ID 已替换；
  - ATT 文案与隐私政策一致；
  - SKAdNetwork 列表已更新；
  - 聚合后台使用生产参数。

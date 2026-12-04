# SDK 公共 API 与初始化配置

本文基于 SDK 2.3.0 的公开 `AlxAds` 模块（`AlxAds.framework/Headers` 与 `AlxAds.swiftinterface`）。只列集成常用的公共 API；内部类（`AlxSdkManager`、`AlxBase*` 等）不要直接调用。

## 1. `AlxSdk`：初始化与全局配置

| Swift | Objective-C | 说明 |
| --- | --- | --- |
| `AlxSdk.initializeSDK(token:sid:appId:)` | `+[AlxSdk initializeSDKWithToken:sid:appId:]` | 初始化；主线程调用 |
| `AlxSdk.isSDKInit()` | `+[AlxSdk isSDKInit]` | 是否已初始化 |
| `AlxSdk.setHost(hostUrl:)` | `+[AlxSdk setHostWithHostUrl:]` | 自定义服务端地址；首次广告请求前调用 |
| `AlxSdk.setDebug(_:)` | `+[AlxSdk setDebug:]` | Debug 日志；仅 Debug |
| `AlxSdk.getSDKVersion()` | `+[AlxSdk getSDKVersion]` | SDK 版本 |
| `AlxSdk.getRixEngineHost()` | `+[AlxSdk getRixEngineHost]` | 当前 host，便于确认环境 |
| `AlxSdk.getPubToken()` / `getPubSid()` / `getAppID()` | 同名 | 当前配置 |
| `AlxSdk.getOMSDKVersion()` | `+[AlxSdk getOMSDKVersion]` | OMSDK 版本 |
| `AlxSdk.getAlxUserID()` | `+[AlxSdk getAlxUserID]` | 用户 ID |
| `AlxSdk.addExtraParameters(key:value:)` | `+[AlxSdk addExtraParametersWithKey:value:]` | 全局扩展参数；value 可为 String/Number/Bool/Array/Dictionary |
| `AlxSdk.getExtraParameters()` | `+[AlxSdk getExtraParameters]` | 读取扩展参数 |
| `AlxSdk.setGDPRConsent(_:)` | `+[AlxSdk setGDPRConsent:]` | GDPR 同意 |
| `AlxSdk.setGDPRConsentMessage(_:)` | `+[AlxSdk setGDPRConsentMessage:]` | TCF 字符串 |
| `AlxSdk.setCOPPAConsent(_:)` | `+[AlxSdk setCOPPAConsent:]` | COPPA |
| `AlxSdk.setCCPA(_:)` | `+[AlxSdk setCCPA:]` | `"1"` = Do Not Sell |

### 1.1 推荐初始化（Swift）

```swift
import UIKit
import AlxAds

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        // 不要阻塞首帧；初始化推迟到 main queue 的下一次 runloop。
        DispatchQueue.main.async {
            RixAdsBootstrap.start()
        }
        return true
    }
}

enum RixAdsBootstrap {
    static func start() {
        guard !AlxSdk.isSDKInit() else { return }

        AlxSdk.initializeSDK(
            token: "YOUR_TOKEN",
            sid: "YOUR_SID",
            appId: "YOUR_APP_ID"
        )

        #if DEBUG
        AlxSdk.setHost(hostUrl: "https://your-test-host/rtb")
        AlxSdk.setDebug(true)
        #endif

        // 隐私：按 CMP / 地区实际情况设置，首次广告请求前完成。
        AlxSdk.setGDPRConsent(false)
        AlxSdk.setGDPRConsentMessage("")
        AlxSdk.setCOPPAConsent(false)
        AlxSdk.setCCPA("0")

        // 全局扩展参数（可选）
        AlxSdk.addExtraParameters(key: "uid2_token", value: "YOUR_UID2_TOKEN")
    }
}
```

说明：

- Demo 的顺序是 `initializeSDK` 后 `setHost`；保持这个顺序即可，只要**首次广告请求前** host 已确定。
- 也可以把 host 写进 `Info.plist` 的 `RixEngineHost`，SDK 会读取；与 `setHost` 二选一。
- 未设置 host 时 SDK 可能回退到 Demo 测试域名。Release 包必须确认 `AlxSdk.getRixEngineHost()` 是生产地址。

### 1.2 推荐初始化（Objective-C）

```objc
#import "AppDelegate.h"
#import <AlxAds/AlxAds-Swift.h>

@implementation AppDelegate

- (BOOL)application:(UIApplication *)application
    didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    dispatch_async(dispatch_get_main_queue(), ^{
        [self startRixAds];
    });
    return YES;
}

- (void)startRixAds {
    if ([AlxSdk isSDKInit]) { return; }

    [AlxSdk initializeSDKWithToken:@"YOUR_TOKEN" sid:@"YOUR_SID" appId:@"YOUR_APP_ID"];

#if DEBUG
    [AlxSdk setHostWithHostUrl:@"https://your-test-host/rtb"];
    [AlxSdk setDebug:YES];
#endif

    [AlxSdk setGDPRConsent:NO];
    [AlxSdk setGDPRConsentMessage:@""];
    [AlxSdk setCOPPAConsent:NO];
    [AlxSdk setCCPA:@"0"];
    [AlxSdk addExtraParametersWithKey:@"uid2_token" value:@"YOUR_UID2_TOKEN"];
}

@end
```

### 1.3 线程与生命周期

- `initializeSDK` 必须在主线程调用。SDK 内部会做缓存、UA 等初始化；在后台线程调用可能出现不可预期行为。
- 不要在 `didFinishLaunching` 同步做重初始化；Demo 用 `DispatchQueue.main.async` 推迟到首帧后。
- 初始化只做一次；多页面重复初始化不会带来收益，还可能重置状态。
- App 从后台回前台不需要重新初始化。

## 2. `AlxAdRequest`：单次请求参数

```swift
let request = AlxAdRequest().withUserExt([
    "custom_key": "custom_value"
])
ad.loadAd(adUnitId: "YOUR_UNIT_ID", request: request)
```

```objc
AlxAdRequest *request = [[AlxAdRequest alloc] init];
request.userExt = @{@"custom_key": @"custom_value"};
[ad loadAdWithAdUnitId:@"YOUR_UNIT_ID" request:request];
```

`userExt` 是 `[String: String]`，只能放字符串；数值请转字符串。

### 2.1 竞价底价

`AlxAdConstant.KEY.BIDDING_FLOOR` 是**请求扩展字段**，不是通知 URL 宏：

```swift
let request = AlxAdRequest().withUserExt([
    AlxAdConstant.KEY.BIDDING_FLOOR: "1.20"
])
```

只在聚合/竞价链路需要时设置，不要硬编码高底价导致测试无填充。

## 3. 竞价通知（C2S / 聚合）

所有广告对象（`AlxSplashAd`、`AlxInterstitialAd`、`AlxRewardVideoAd`、`AlxBannerAdView`、`AlxNativeAd`）都实现 `AlxAdDelegate`：

```swift
func getPrice() -> Double
func reportBiddingWin(extra: [String: Any])
func reportBiddingLoss(extra: [String: Any])
func reportBiddingImpression(extra: [String: Any])
```

Objective-C 对应：

```objc
- (double)getPrice;
- (void)reportBiddingWinWithExtra:(NSDictionary<NSString *, id> *)extra;
- (void)reportBiddingLossWithExtra:(NSDictionary<NSString *, id> *)extra;
- (void)reportBiddingImpressionWithExtra:(NSDictionary<NSString *, id> *)extra;
```

### 3.1 调用时机

| 时机 | 调用 | 说明 |
| --- | --- | --- |
| 广告加载成功（直投/竞价链路） | `reportBiddingWin(extra:)` | 使用广告返回的 `nurl`；`nurl` 为空时 SDK 不上报 |
| 广告曝光回调 | `reportBiddingImpression(extra:)` | 使用 `burl`；**不能用加载成功代替** |
| 聚合判定竞败 | `reportBiddingLoss(extra:)` | 使用 `lurl`；通常由适配器内部调用 |

- **直投且不参与竞价**：这些调用可以省略；以账号/运营要求为准。
- **参与 C2S 竞价**：加载成功上报 win，曝光回调上报 impression；不要同时调用旧的 `reportBiddingUrl()`/`reportChargingUrl()`，否则可能重复上报。
- **使用聚合适配器**：适配器已经处理 win/loss/impression，宿主不要再对同一个广告对象调用，避免重复。
- 旧 API `reportBiddingUrl()` / `reportChargingUrl()` 仅为兼容保留；新代码不要使用。
- 所有方法传 `[:]` 即可表示无扩展参数；缺失/无效宏会保留原名交由后台处理。

### 3.2 扩展参数 key

| key | 用途 | 值 |
| --- | --- | --- |
| `AlxAdConstant.KEY.BIDDING_WIN_PRICE` | 对手竞胜价，对应 `${WIN_PRICE}` | 非负数值或数值字符串 |
| `AlxAdConstant.KEY.BIDDING_SECOND_PRICE` | 二价，对应 `${SECOND_PRICE}` | 非负数值或数值字符串 |
| `AlxAdConstant.KEY.BIDDING_LOSS_REASON` | 竞败原因，对应 `${AUCTION_LOSS}` | `AlxAdConstant.BIDDING_LOSS_REASON.*` |
| `AlxAdConstant.KEY.BIDDING_ADN_ID` | 竞胜方渠道，对应 `${ADN_ID}` | `AlxAdConstant.BIDDING_ADN_ID.*`（1001–1004） |
| `AlxAdConstant.KEY.BIDDING_FLOOR` | 请求底价 | 仅用于请求 `userExt` |

`BIDDING_LOSS_REASON`：`TIMEOUT`、`EXPIRE`、`LOW_PRICE_IN_HB`、`LOW_PRICE_IN_NORMAL`、`LOW_FLOOR`、`OTHER`。

`BIDDING_ADN_ID`：`SAME_TO_NORMAL`、`SAME_TO_BIDDING`、`OWN`、`OTHER`。

示例：

```swift
var extra: [String: Any] = [:]
extra[AlxAdConstant.KEY.BIDDING_WIN_PRICE] = 1.85
extra[AlxAdConstant.KEY.BIDDING_SECOND_PRICE] = 1.20
extra[AlxAdConstant.KEY.BIDDING_LOSS_REASON] = AlxAdConstant.BIDDING_LOSS_REASON.LOW_PRICE_IN_HB
extra[AlxAdConstant.KEY.BIDDING_ADN_ID] = AlxAdConstant.BIDDING_ADN_ID.OTHER
ad.reportBiddingLoss(extra: extra)
```

## 4. 错误处理

SDK 的回调错误是 `Error` / `NSError`。公开头文件没有稳定的错误码枚举，集成时：

```swift
func interstitialAdFailToLoad(_ ad: AlxInterstitialAd, didFailWithError error: Error) {
    let ns = error as NSError
    print("RixAds load failed: domain=\(ns.domain) code=\(ns.code) desc=\(ns.localizedDescription)")
}
```

排查时记录 `domain` / `code` / `localizedDescription`，并附上 `AlxSdk.getSDKVersion()`、`AlxSdk.getRixEngineHost()`、广告位 ID、设备/系统版本。不要只打印 `error.localizedDescription`。

常见“错误”其实不是错误：

- **No fill**：账号/地区/广告位无需求，或新广告位未起量。换测试广告位或稍后重试。
- **测试设备未加白名单**：后台加白名单后再测。
- **弱网/首次启动**：重试策略见 `troubleshooting.md`。

## 5. 诊断信息

```swift
print("""
RixAds: version=\(AlxSdk.getSDKVersion())
initialized=\(AlxSdk.isSDKInit())
host=\(AlxSdk.getRixEngineHost())
appId=\(AlxSdk.getAppID()) sid=\(AlxSdk.getPubSid())
om=\(AlxSdk.getOMSDKVersion())
user=\(AlxSdk.getAlxUserID())
""")
```

不要在生产日志中打印完整 token。

## 6. 公开但通常不需要直接用的 API

- `AlxSdk.getSDKName()`：SDK 名称。
- `AlxUtil` / `AlxLog` / `AlxUserAgentService` / `AlxMraid*`：SDK 内部工具或自定义 Web 广告场景，常规集成不用。
- `AlxBaseNativeAdView` / `AlxBaseAdView`：自定义容器基类；优先使用 `AlxNativeAd.registerView` 方案。

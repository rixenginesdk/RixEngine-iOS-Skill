# 广告格式：开屏 / 插屏 / 激励视频 / Banner / 原生

本文示例默认：

- 已按 `sdk-api.md` 完成初始化。
- Swift 示例使用 `import AlxAds`；ObjC 使用 `#import <AlxAds/AlxAds-Swift.h>`。
- 广告对象必须被强引用；示例中的 `private var ad` 就是为此。
- 每个广告对象只展示一次；展示后重新 `loadAd`。
- `showAd` 前先 `isReady()`。

---

## 1. 开屏 Splash（`AlxSplashAd`）

### 1.1 关键 API

| API | 说明 |
| --- | --- |
| `loadAd(adUnitId:)` | 加载 |
| `showAd(present:)` | 从某个 VC 展示 |
| `showAd(inWindow:)` | 直接挂到 window；启动开屏常用 |
| `autoCloseOnFinish` | 倒计时/播放结束是否自动关闭；默认 `false`（海外手动关闭），国内可设 `true` |
| `customBottomView` | 底部自定义视图（Logo 等） |
| `splashAdCountdown(_:countdown:)` | 倒计时回调 |
| `isReady()` / `destroy()` / `getPrice()` | 状态/销毁/价格 |

### 1.2 Swift 控制器

```swift
import UIKit
import AlxAds

final class SplashAdController: NSObject, AlxSplashAdDelegate {
    private var splashAd: AlxSplashAd?
    private var didShow = false
    var onClose: (() -> Void)?

    func load(adUnitID: String) {
        let ad = AlxSplashAd()
        ad.delegate = self
        ad.autoCloseOnFinish = false
        splashAd = ad
        ad.loadAd(adUnitId: adUnitID)
    }

    /// 在 window 已可见后调用；不要在 viewDidLoad 里立刻 show。
    func showIfReady(in window: UIWindow) {
        guard !didShow, let ad = splashAd, ad.isReady() else { return }
        didShow = true
        ad.showAd(inWindow: window)
    }

    func fallbackToAppUI() {
        // 加载失败/超时时由宿主决定是否跳过开屏
        onClose?()
    }

    // MARK: - AlxSplashAdDelegate

    func splashAdDidLoad(_ ad: AlxSplashAd) {
        print("RixAds splash loaded, price=\(ad.getPrice())")
    }

    func splashAdDidFailToLoad(_ ad: AlxSplashAd, didFailWithError error: Error) {
        print("RixAds splash failed: \((error as NSError).code) \(error.localizedDescription)")
        fallbackToAppUI()
    }

    func splashAdDidShow(_ ad: AlxSplashAd) {
        print("RixAds splash shown")
    }

    func splashAdDidClick(_ ad: AlxSplashAd) {
        print("RixAds splash clicked")
    }

    func splashAdDidClose(_ ad: AlxSplashAd) {
        splashAd = nil
        onClose?()
    }

    func splashAdRenderDidFail(_ ad: AlxSplashAd, didFailWithError error: Error) {
        print("RixAds splash render failed: \(error.localizedDescription)")
        splashAd = nil
        fallbackToAppUI()
    }

    func splashAdCountdown(_ ad: AlxSplashAd, countdown: Int) {
        print("RixAds splash countdown: \(countdown)")
    }
}
```

### 1.3 生命周期建议

1. App 启动后尽早 `load`，但不要阻塞首帧。
2. 根 VC 出现、window 可见后 `showIfReady`。
3. 设置加载超时（例如 3–5 秒）；超时直接进 App，不要一直白屏。
4. 开屏展示期间不要重复创建/加载第二个开屏。
5. `autoCloseOnFinish`：海外通常 `false`（用户手动关），国内可 `true`（自动关闭进主页）；按产品要求设置。

### 1.4 Objective-C

```objc
AlxSplashAd *splash = [[AlxSplashAd alloc] init];
splash.delegate = self;
splash.autoCloseOnFinish = NO;
self.splashAd = splash;
[splash loadAdWithAdUnitId:@"YOUR_SPLASH_UNIT_ID"];

// window 可见后
if (self.splashAd.isReady) {
    [self.splashAd showAdInWindow:self.window];
}
```

---

## 2. 插屏 Interstitial（`AlxInterstitialAd`）

### 2.1 Swift 控制器

```swift
import UIKit
import AlxAds

final class InterstitialAdController: NSObject, AlxInterstitialAdDelegate {
    private var interstitialAd: AlxInterstitialAd?
    private var isLoading = false
    private var didShow = false
    var onClose: (() -> Void)?

    func load(adUnitID: String) {
        guard !isLoading else { return }
        isLoading = true
        didShow = false

        let ad = AlxInterstitialAd()
        ad.delegate = self
        interstitialAd = ad
        ad.loadAd(adUnitId: adUnitID)
    }

    func show(from viewController: UIViewController) {
        guard !didShow, let ad = interstitialAd, ad.isReady() else {
            print("RixAds interstitial not ready")
            return
        }
        didShow = true
        ad.showAd(present: viewController)
    }

    // MARK: - AlxInterstitialAdDelegate

    func interstitialAdLoad(_ ad: AlxInterstitialAd) {
        isLoading = false
        print("RixAds interstitial loaded, price=\(ad.getPrice())")
    }

    func interstitialAdFailToLoad(_ ad: AlxInterstitialAd, didFailWithError error: Error) {
        isLoading = false
        print("RixAds interstitial failed: \(error.localizedDescription)")
    }

    func interstitialAdImpression(_ ad: AlxInterstitialAd) {
        print("RixAds interstitial impression")
    }

    func interstitialAdClick(_ ad: AlxInterstitialAd) {
        print("RixAds interstitial click")
    }

    func interstitialAdClose(_ ad: AlxInterstitialAd) {
        // 关闭后该对象不可复用，需要重新 load
        interstitialAd = nil
        onClose?()
    }

    func interstitialAdRenderFail(_ ad: AlxInterstitialAd, didFailWithError error: Error) {
        print("RixAds interstitial render failed: \(error.localizedDescription)")
        interstitialAd = nil
        onClose?()
    }
}
```

### 2.2 生命周期建议

- 在页面切换/关卡结束前提前 `load`，到点再 `show`。
- 展示失败（`isReady == false`）不要阻塞主流程。
- `close` 后重新加载；同一个对象不要连续 `show` 两次。
- 插屏有两种素材（视频/图片），SDK 用同一个 `AlxInterstitialAd`，只是广告位不同。

### 2.3 Objective-C

```objc
AlxInterstitialAd *ad = [[AlxInterstitialAd alloc] init];
ad.delegate = self;
self.interstitialAd = ad;
[ad loadAdWithAdUnitId:@"YOUR_INTERSTITIAL_UNIT_ID"];

if (self.interstitialAd.isReady) {
    [self.interstitialAd showAdWithPresent:self];
}
```

---

## 3. 激励视频 Rewarded（`AlxRewardVideoAd`）

### 3.1 最重要的一条

**奖励必须在 `rewardVideoAdReward(_:)` 回调里发放**，不能在 `close` 或 `impression` 里发放。否则用户可能没看完就拿到奖励，或被平台判违规。

### 3.2 Swift 控制器

```swift
import UIKit
import AlxAds

final class RewardedAdController: NSObject, AlxRewardVideoAdDelegate {
    private var rewardedAd: AlxRewardVideoAd?
    private var isLoading = false
    private var didShow = false
    private var didReward = false
    var onReward: (() -> Void)?
    var onClose: (() -> Void)?

    func load(adUnitID: String) {
        guard !isLoading else { return }
        isLoading = true
        didShow = false
        didReward = false

        let ad = AlxRewardVideoAd()
        ad.delegate = self
        rewardedAd = ad
        ad.loadAd(adUnitId: adUnitID)
    }

    func show(from viewController: UIViewController) {
        guard !didShow, let ad = rewardedAd, ad.isReady() else {
            print("RixAds rewarded not ready")
            return
        }
        didShow = true
        ad.showAd(present: viewController)
    }

    // MARK: - AlxRewardVideoAdDelegate

    func rewardVideoAdLoad(_ ad: AlxRewardVideoAd) {
        isLoading = false
        print("RixAds rewarded loaded, price=\(ad.getPrice())")
    }

    func rewardVideoAdFailToLoad(_ ad: AlxRewardVideoAd, didFailWithError error: Error) {
        isLoading = false
        print("RixAds rewarded failed: \(error.localizedDescription)")
    }

    func rewardVideoAdImpression(_ ad: AlxRewardVideoAd) {
        print("RixAds rewarded impression")
    }

    func rewardVideoAdClick(_ ad: AlxRewardVideoAd) {
        print("RixAds rewarded click")
    }

    func rewardVideoAdPlayStart(_ ad: AlxRewardVideoAd) {
        print("RixAds rewarded play start")
    }

    func rewardVideoAdPlayEnd(_ ad: AlxRewardVideoAd) {
        print("RixAds rewarded play end")
    }

    func rewardVideoAdReward(_ ad: AlxRewardVideoAd) {
        guard !didReward else { return }
        didReward = true
        onReward?()
    }

    func rewardVideoAdPlayFail(_ ad: AlxRewardVideoAd, didFailWithError error: Error) {
        print("RixAds rewarded play failed: \(error.localizedDescription)")
        rewardedAd = nil
        onClose?()
    }

    func rewardVideoAdClose(_ ad: AlxRewardVideoAd) {
        rewardedAd = nil
        onClose?()
    }
}
```

### 3.3 生命周期建议

- 入口按钮点击前预加载；展示时 `isReady()`。
- 用 `didReward` 防重复发奖；服务端校验场景把发奖放到服务端回调/校验之后。
- `close` 后重新加载，不要复用。
- 用户中途关闭：没有 `reward` 回调就不发奖。

### 3.4 Objective-C

```objc
AlxRewardVideoAd *ad = [[AlxRewardVideoAd alloc] init];
ad.delegate = self;
self.rewardedAd = ad;
[ad loadAdWithAdUnitId:@"YOUR_REWARDED_UNIT_ID"];

// AlxRewardVideoAdDelegate
- (void)rewardVideoAdReward:(AlxRewardVideoAd *)ad {
    // 在这里发奖
}
- (void)rewardVideoAdClose:(AlxRewardVideoAd *)ad {
    self.rewardedAd = nil;
}
```

---

## 4. Banner（`AlxBannerAdView`）

### 4.1 关键属性

| 属性 | 说明 |
| --- | --- |
| `delegate` | `AlxBannerViewAdDelegate` |
| `rootViewController` | 点击后展示落地页的 VC，通常是包含 banner 的 VC |
| `refreshInterval` | 自动刷新秒数；`0` 关闭，默认 30；有效范围 0 或 30–120 |
| `isHideClose` | 是否隐藏关闭按钮 |
| `loadAd(adUnitId:)` / `isReady()` / `destroy()` | 加载/状态/销毁 |

### 4.2 Swift VC

```swift
import UIKit
import AlxAds

final class BannerAdViewController: UIViewController, AlxBannerViewAdDelegate {
    private let bannerView = AlxBannerAdView()

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .white

        bannerView.translatesAutoresizingMaskIntoConstraints = false
        bannerView.delegate = self
        bannerView.rootViewController = self
        bannerView.refreshInterval = 30
        bannerView.isHideClose = false
        view.addSubview(bannerView)

        NSLayoutConstraint.activate([
            bannerView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            bannerView.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            bannerView.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor),
            // 宽度确定后高度由 SDK 素材决定；不要强行写死高度
        ])

        bannerView.loadAd(adUnitId: "YOUR_BANNER_UNIT_ID")
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        // 仅在真正离开/关闭页面时销毁；不要在点击广告弹出落地页或 push 子页面时销毁。
        if isMovingFromParent || isBeingDismissed {
            bannerView.destroy()
        }
    }

    deinit {
        bannerView.destroy()
    }

    // MARK: - AlxBannerViewAdDelegate

    func bannerViewAdLoad(_ bannerView: AlxBannerAdView) {
        print("RixAds banner loaded, price=\(bannerView.getPrice())")
    }

    func bannerViewAdFailToLoad(_ bannerView: AlxBannerAdView, didFailWithError error: Error) {
        print("RixAds banner failed: \(error.localizedDescription)")
    }

    func bannerViewAdImpression(_ bannerView: AlxBannerAdView) {
        print("RixAds banner impression")
    }

    func bannerViewAdClick(_ bannerView: AlxBannerAdView) {
        print("RixAds banner click")
    }

    func bannerViewAdClose(_ bannerView: AlxBannerAdView) {
        bannerView.removeFromSuperview()
    }
}
```

### 4.3 常见问题

- **不显示**：没加进视图层级、没有宽/高约束、`rootViewController` 为 nil、banner 对象被释放。
- **高度为 0**：只给了宽度约束即可；SDK 会根据素材调整高度。若宿主容器强制高度，可能裁切。
- **重复广告/刷新过快**：`refreshInterval` 设为 0 或 30–120；不要设 1–29。
- **离开页面仍在刷新**：调用 `destroy()`；再次进入重新创建/加载。
- XIB 中使用：把 `UIView` 的 Custom Class 设为 `AlxBannerAdView`，IBOutlet 连接，代码里设置 delegate/rootViewController 后 `loadAd`。

### 4.4 Objective-C

```objc
AlxBannerAdView *banner = [[AlxBannerAdView alloc] initWithFrame:CGRectZero];
banner.translatesAutoresizingMaskIntoConstraints = NO;
banner.delegate = self;
banner.rootViewController = self;
banner.refreshInterval = 30;
[self.view addSubview:banner];
[banner loadAdWithAdUnitId:@"YOUR_BANNER_UNIT_ID"];
```

---

## 5. 原生 Native（`AlxNativeAdLoader` + `AlxNativeAd`）

原生广告由宿主自绘 UI；SDK 返回素材和交互绑定。核心是：

1. `AlxNativeAdLoader(adUnitID:)` 加载，回调 `[AlxNativeAd]`。
2. 用 `title` / `desc` / `icon` / `images` / `callToAction` / `mediaContent` 渲染。
3. 把 `AlxMediaView` 的 `setMediaContent(nativeAd.mediaContent)` 设置好。
4. 所有可点击视图放进 `container`，调用 `registerView(container:clickableViews:closeView:)`。
5. 不再使用时 `unregisterView()` / 移除容器。

### 5.1 Swift 加载器

```swift
import UIKit
import AlxAds

final class NativeAdController: NSObject, AlxNativeAdLoaderDelegate {
    private var loader: AlxNativeAdLoader?
    private var nativeAd: AlxNativeAd?
    var onLoaded: ((AlxNativeAd) -> Void)?

    func load(adUnitID: String) {
        let loader = AlxNativeAdLoader(adUnitID: adUnitID)
        loader.delegate = self
        self.loader = loader
        loader.loadAd()
    }

    func nativeAdLoaded(didReceive ads: [AlxNativeAd]) {
        guard let ad = ads.first else { return }
        nativeAd = ad
        onLoaded?(ad)
    }

    func nativeAdFailToLoad(didFailWithError error: Error) {
        print("RixAds native failed: \(error.localizedDescription)")
    }
}
```

### 5.2 Swift 渲染 + 绑定

```swift
import UIKit
import AlxAds

final class NativeAdView: UIView, AlxNativeAdDelegate {
    private let iconView = UIImageView()
    private let titleLabel = UILabel()
    private let descLabel = UILabel()
    private let mediaView = AlxMediaView()
    private let ctaLabel = UILabel()
    private let closeButton = UIButton(type: .system)

    private var nativeAd: AlxNativeAd?

    func bind(_ ad: AlxNativeAd, rootViewController: UIViewController?) {
        nativeAd = ad
        ad.delegate = self
        ad.rootViewController = rootViewController

        titleLabel.text = ad.title
        descLabel.text = ad.desc
        ctaLabel.text = ad.callToAction
        mediaView.setMediaContent(ad.mediaContent)

        // 必须在视图层级完成后再 registerView
        ad.registerView(
            container: self,
            clickableViews: [titleLabel, descLabel, mediaView, ctaLabel],
            closeView: closeButton
        )
    }

    func unbind() {
        nativeAd?.unregisterView()
        nativeAd = nil
        mediaView.setMediaContent(nil)
    }

    // MARK: - AlxNativeAdDelegate

    func nativeAdImpression(_ nativeAd: AlxNativeAd) {
        print("RixAds native impression")
    }

    func nativeAdClick(_ nativeAd: AlxNativeAd) {
        print("RixAds native click")
    }

    func nativeAdClose(_ nativeAd: AlxNativeAd) {
        unbind()
        removeFromSuperview()
    }
}
```

> 上面的 `NativeAdView` 省略了子视图创建和约束代码；实际工程按 Demo 的 `RixNativeVC` 布局即可。关键点是 `container` 必须包含所有 `clickableViews`，且 `registerView` 在视图已经 addSubview 之后调用。

### 5.3 素材字段

| 字段 | 说明 |
| --- | --- |
| `title` / `desc` | 标题/描述 |
| `icon` | icon URL + 宽高 |
| `images` | 组图素材 |
| `callToAction` | 按钮文案 |
| `adSource` | 广告来源 |
| `adLogo` | 广告标识图（合规展示） |
| `mediaContent` | 视频/图片媒体；`hasVideo`、`aspectRatio`、`videoDelegate` |
| `createType` | 0 未知、1 大图、2 小图、3 组图、4 视频 |

合规提示：原生广告必须展示“广告”标识/来源（`adLogo` / “AD” 标记），不要遮挡关闭按钮。

### 5.4 Objective-C

```objc
AlxNativeAdLoader *loader = [[AlxNativeAdLoader alloc] initWithAdUnitID:@"YOUR_NATIVE_UNIT_ID"];
loader.delegate = self;
self.loader = loader;
[loader loadAd];

// AlxNativeAdLoaderDelegate
- (void)nativeAdLoadedWithDidReceive:(NSArray<AlxNativeAd *> *)ads {
    AlxNativeAd *ad = ads.firstObject;
    self.nativeAd = ad;
    ad.delegate = self;
    ad.rootViewController = self;
    [ad registerViewWithContainer:self.nativeContainer
                   clickableViews:@[self.titleLabel, self.iconView, self.mediaView, self.ctaLabel]
                        closeView:self.closeButton];
}
```

---

## 6. 竞价通知在广告位中的位置（可选）

只有参与 C2S 竞价/需要回传时才加，且不要与聚合适配器重复：

```swift
func interstitialAdLoad(_ ad: AlxInterstitialAd) {
    ad.reportBiddingWin(extra: [:])          // 加载成功 = 竞胜（直投场景）
}

func interstitialAdImpression(_ ad: AlxInterstitialAd) {
    ad.reportBiddingImpression(extra: [:])   // 曝光时计费
}
```

旧 Demo 中的 `reportBiddingUrl()` / `reportChargingUrl()` 是兼容接口；新代码不要使用。

---

## 7. 各格式联调清单

| 检查 | 开屏 | 插屏 | 激励 | Banner | 原生 |
| --- | --- | --- | --- | --- | --- |
| 初始化完成 | ✓ | ✓ | ✓ | ✓ | ✓ |
| 主线程创建/展示 | ✓ | ✓ | ✓ | ✓ | ✓ |
| 强引用广告对象 | ✓ | ✓ | ✓ | ✓ | ✓ |
| `isReady()` 后展示 | ✓ | ✓ | ✓ | — | — |
| `rootViewController` | — | — | — | ✓ | ✓ |
| 关闭/离开销毁 | ✓ | ✓ | ✓ | ✓ | ✓ |
| 奖励回调发奖 | — | — | ✓ | — | — |
| 广告标识/来源 | — | — | — | — | ✓ |
| 重复展示保护 | ✓ | ✓ | ✓ | — | — |

---

## 8. SwiftUI 宿主集成补充

现代 Xcode 16 工程默认使用 SwiftUI 生命周期（`@main struct YourApp: App`）：

- **初始化**：在根视图 `.task` 或 `@UIApplicationDelegateAdaptor` 首帧后异步调用 `AlxSdk.initializeSDK(...)`（用 `AlxSdk.isSDKInit()` 保证幂等）。
- **获取 `UIWindow` / 顶层 `UIViewController`**（用于开屏、插屏、激励视频展示及 Banner `rootViewController`）：

```swift
import UIKit

@MainActor
enum RixWindowHelper {
    static var keyWindow: UIWindow? {
        UIApplication.shared.connectedScenes
            .compactMap { $0 as? UIWindowScene }
            .flatMap { $0.windows }
            .first { $0.isKeyWindow }
    }

    static var topViewController: UIViewController? {
        var vc = keyWindow?.rootViewController
        while let presented = vc?.presentedViewController {
            vc = presented
        }
        return vc
    }
}
```

- **Banner 封装（`UIViewRepresentable`）**：

```swift
import SwiftUI
import AlxAds

struct RixBannerRepresentable: UIViewRepresentable {
    let adUnitID: String

    func makeUIView(context: Context) -> AlxBannerAdView {
        let banner = AlxBannerAdView()
        banner.rootViewController = RixWindowHelper.topViewController
        banner.refreshInterval = 30
        banner.loadAd(adUnitId: adUnitID)
        return banner
    }

    func updateUIView(_ uiView: AlxBannerAdView, context: Context) {
        if uiView.rootViewController == nil {
            uiView.rootViewController = RixWindowHelper.topViewController
        }
    }

    static func dismantleUIView(_ uiView: AlxBannerAdView, coordinator: ()) {
        uiView.destroy()
    }
}
```

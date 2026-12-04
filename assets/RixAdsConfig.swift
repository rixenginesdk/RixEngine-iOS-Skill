//
//  RixAdsConfig.swift
//  RixEngine Ads integration template
//
//  把本文件加入宿主 App target，替换 YOUR_* 占位符。
//  不要把真实 token 提交到公开仓库；用 xcconfig / Secrets 管理也可以。
//

import Foundation

enum RixAdsConfig {
    // MARK: - RixEngine 应用配置（必填）

    static let token = "YOUR_TOKEN"
    static let sid = "YOUR_SID"
    static let appId = "YOUR_APP_ID"

    /// 自定义服务端地址；nil 时使用 SDK 默认/Info.plist 的 RixEngineHost。
    /// 测试地址只允许在 Debug 使用。
    static let host: String? = nil

    // MARK: - 广告位（按需填写）

    enum AdUnits {
        static let splash = "YOUR_SPLASH_AD_UNIT_ID"
        static let interstitial = "YOUR_INTERSTITIAL_AD_UNIT_ID"
        static let rewarded = "YOUR_REWARDED_AD_UNIT_ID"
        static let banner = "YOUR_BANNER_AD_UNIT_ID"
        static let native = "YOUR_NATIVE_AD_UNIT_ID"
    }

    // MARK: - 行为开关

    static let enableDebugLogging = true
    static let enableBiddingCallbacks = false
}

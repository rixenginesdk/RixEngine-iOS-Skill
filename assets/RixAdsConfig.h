//
//  RixAdsConfig.h
//  RixEngine Ads integration template (Objective-C)
//
//  把本文件与 .m 加入宿主 App target，替换 YOUR_* 占位符。
//

#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

@interface RixAdsConfig : NSObject

@property (class, nonatomic, copy, readonly) NSString *token;
@property (class, nonatomic, copy, readonly) NSString *sid;
@property (class, nonatomic, copy, readonly) NSString *appId;

/// 自定义服务端地址；nil 时使用 SDK 默认/Info.plist 的 RixEngineHost。
@property (class, nonatomic, copy, readonly, nullable) NSString *host;

@property (class, nonatomic, copy, readonly) NSString *splashAdUnitID;
@property (class, nonatomic, copy, readonly) NSString *interstitialAdUnitID;
@property (class, nonatomic, copy, readonly) NSString *rewardedAdUnitID;
@property (class, nonatomic, copy, readonly) NSString *bannerAdUnitID;
@property (class, nonatomic, copy, readonly) NSString *nativeAdUnitID;

@property (class, nonatomic, readonly) BOOL enableDebugLogging;

@end

NS_ASSUME_NONNULL_END

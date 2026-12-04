//
//  RixAdsConfig.m
//  RixEngine Ads integration template (Objective-C)
//

#import "RixAdsConfig.h"

@implementation RixAdsConfig

+ (NSString *)token { return @"YOUR_TOKEN"; }
+ (NSString *)sid { return @"YOUR_SID"; }
+ (NSString *)appId { return @"YOUR_APP_ID"; }
+ (NSString *)host { return nil; }

+ (NSString *)splashAdUnitID { return @"YOUR_SPLASH_AD_UNIT_ID"; }
+ (NSString *)interstitialAdUnitID { return @"YOUR_INTERSTITIAL_AD_UNIT_ID"; }
+ (NSString *)rewardedAdUnitID { return @"YOUR_REWARDED_AD_UNIT_ID"; }
+ (NSString *)bannerAdUnitID { return @"YOUR_BANNER_AD_UNIT_ID"; }
+ (NSString *)nativeAdUnitID { return @"YOUR_NATIVE_AD_UNIT_ID"; }

+ (BOOL)enableDebugLogging { return YES; }

@end

# 验收：静态检查、编译、运行冒烟

验收分三层，不要跳级：

1. **静态检查**：依赖、部署目标、初始化、plist、适配器冲突。
2. **编译**：真实宿主工程 `xcodebuild` 成功。
3. **运行**：初始化日志、广告加载/展示回调；有真实广告位才算完整。

## 1. 静态检查

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/verify_integration.py --root <宿主工程根目录>
```

常用参数：

```bash
# 机器可读
python3 .agents/skills/rixengine-ads-ios-integration/scripts/verify_integration.py --root . --json

# 预期集成方式（出现其他方式报 error）
python3 .agents/skills/rixengine-ads-ios-integration/scripts/verify_integration.py --root . --expect spm

# 把 warning 也当失败（CI 用）
python3 .agents/skills/rixengine-ads-ios-integration/scripts/verify_integration.py --root . --strict
```

### 检查项

| 检查 | 级别 | 说明 |
| --- | --- | --- |
| 找到 iOS 工程 | error | 没有 `.xcodeproj`/`Package.swift` 视为不适用 |
| 恰好一种集成方式 | error | Pod + SPM/手动 同时出现 |
| `AlxAds`/`RixEngineAds` 依赖 | error | 完全没找到 |
| Deployment Target ≥ 15.0 | error | 低于则不能链接 |
| 源码有 `import AlxAds` / ObjC 导入 | error | 有依赖但没使用 |
| 源码有初始化调用 | error | 找不到 `AlxSdk.initializeSDK` / `initializeSDKWithToken` |
| 仅由聚合适配器初始化 | warning | 宿主无直接初始化时，确认 adapter 凭证一致 |
| `setHost` / `setDebug` 在 Release 生效 | warning | 检查是否包了 `#if DEBUG` |
| `NSUserTrackingUsageDescription` | warning | 使用 ATT 时必须 |
| `SKAdNetworkItems` | warning | 建议非空 |
| `RixEngineHost` | info | 可选 |
| ObjC/混编 `-ObjC` | warning | 适配器/ObjC 需要 |
| 旧竞价 API | warning | `reportBiddingUrl` / `reportChargingUrl` |
| 占位符 `YOUR_*` | warning | 发布前必须替换 |
| Swift + ObjC 同平台适配器 | error | 运行时类名冲突 |
| AdMob 有适配器但无 `GADApplicationIdentifier` | warning | 可能启动失败 |

退出码：`0` 无 error；`1` 有 error（`--strict` 时 warning 也算）；`2` 参数/读取错误。

## 2. 编译

> 如果当前环境没有 Xcode、模拟器或签名条件，不要伪造构建结果：至少完成静态检查，并在交付报告中明确写出“未编译/未运行”及原因。


### 2.1 先列 scheme

```bash
xcodebuild -list -workspace <App.xcworkspace>
# 或
xcodebuild -list -project <App.xcodeproj>
```

### 2.2 模拟器构建（推荐先做）

```bash
xcodebuild \
  -workspace <App.xcworkspace> \
  -scheme <Scheme> \
  -configuration Debug \
  -sdk iphonesimulator \
  -destination 'generic/platform=iOS Simulator' \
  CODE_SIGNING_ALLOWED=NO \
  build
```

只有 `.xcodeproj` 时把 `-workspace` 换成 `-project`。有 Pods 时必须用 workspace。

如果出现 DerivedData 权限/路径问题：

```bash
xcodebuild ... -derivedDataPath /tmp/<App>-DerivedData build
```

### 2.3 SPM 解析

```bash
xcodebuild -project <App.xcodeproj> -scheme <Scheme> -resolvePackageDependencies
```

失败时看 `Package.resolved` 与 Xcode 的 Package 日志；必要时 Reset Package Caches。

### 2.4 真机/Release

- 真机需要签名；CI 可用 `CODE_SIGNING_ALLOWED=NO` 只验证编译。
- Release 构建加 `-configuration Release`，并确认 `setHost`/`setDebug` 没有生效。
- 如果 Release 才崩溃，优先查 `#if DEBUG` 包裹的配置是否被业务代码依赖。

### 2.5 常见 exit code

| 输出 | 含义 |
| --- | --- |
| `** BUILD SUCCEEDED **` | 编译通过 |
| `error: ... No such module` | 依赖/模块问题，见 troubleshooting |
| `Multiple commands produce` | 重复集成 |
| `Code Sign error` | 签名配置；CI 加 `CODE_SIGNING_ALLOWED=NO` |
| `The operation couldn't be completed` + simulator | 模拟器 runtime 未安装；换 destination |

## 3. 运行冒烟

### 3.1 初始化

启动 App，确认：

- `AlxSdk.isSDKInit() == true`
- `AlxSdk.getSDKVersion()` 为 `2.3.0`
- `AlxSdk.getRixEngineHost()` 是预期环境
- 没有重复初始化日志

### 3.2 广告

按格式：

| 格式 | 操作 | 期望 |
| --- | --- | --- |
| 开屏 | 冷启动 | 加载成功后在 window 展示；关闭进入首页；失败可跳过 |
| 插屏 | 点加载 → 点展示 | 全屏出现；关闭回调；可重新加载 |
| 激励 | 点加载 → 展示 → 看完 | `reward` 回调发奖；close 后对象释放 |
| Banner | 进入页面 | 视图出现，曝光回调；离开页面停止刷新 |
| 原生 | 加载 → 绑定 | 素材显示；点击跳转；关闭移除 |

### 3.3 无填充怎么判断

- 有 `*FailToLoad` 回调且错误描述是 no fill/无广告：集成大概率正常，是库存/账号/地区问题。
- 回调都不触发、或初始化就失败：才是集成问题。
- 用测试广告位 + 白名单设备复测；仍无填充时找 RixEngine 运营确认广告位状态。

### 3.4 日志

Debug 下 `AlxSdk.setDebug(true)` 会输出请求/回调日志。收集：

```text
SDK version / host / appId / sid
广告位 ID / 格式
请求时间 / 响应时间
错误 domain/code/description
聚合平台 adapter 状态
```

生产日志不要打印 token。

## 4. 验收矩阵

| 项目 | 通过标准 | 证据 |
| --- | --- | --- |
| 依赖安装 | Pod/SPM/手动之一成功 | `Podfile.lock` / `Package.resolved` / pbxproj |
| 静态检查 | 0 error | `verify_integration.py` 输出 |
| Debug 编译 | BUILD SUCCEEDED | xcodebuild 日志 |
| Release 编译 | BUILD SUCCEEDED | xcodebuild 日志 |
| 初始化 | `isSDKInit == true` | 运行日志 |
| 广告加载 | 至少一个格式成功 | 回调日志/截图 |
| 隐私 | ATT 文案、SKAdNetwork、consent | Info.plist + 代码 |
| 聚合（如用） | adapter 初始化 + 测试广告 | 聚合 debugger |

## 5. 交付前最后检查

- [ ] 没有 `YOUR_*` 占位符（或已明确列为待补）
- [ ] 没有 Demo 的 token/sid/appId/ad unit 混入生产
- [ ] 没有同时保留两种集成方式
- [ ] 没有同时引入 Swift + ObjC 适配器
- [ ] `setHost`/`setDebug` 仅在 Debug
- [ ] 没有全局关闭 ATS
- [ ] `verify_integration.py` 无 error
- [ ] `xcodebuild` 成功
- [ ] 交付报告列出未验证项

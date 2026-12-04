# 集成方式：CocoaPods / SPM / 手动 xcframework

## 0. 通用事实

| 项 | 值 |
| --- | --- |
| 版本 | `2.3.0` |
| 最低 iOS | 15.0 |
| Xcode | 16.0+ |
| Pod / SPM 产品名 | `RixEngineAds` |
| 代码模块名 | `AlxAds`（Swift `import AlxAds`；ObjC `<AlxAds/AlxAds-Swift.h>`） |
| 仓库 | `https://github.com/rixenginesdk/RixEngine-iOS-SDK.git` |
| 二进制 | `Sources/AlxAds.xcframework`（动态 framework） |

**只能选一种集成方式。** 判断当前工程用了哪种：

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/detect_ios_project.py --root .
```

---

## 1. CocoaPods

### 1.1 适用

- 宿主已有 `Podfile` / 已在用 CocoaPods。
- 希望用脚本完成依赖安装。
- 不排斥 `use_frameworks!`。

### 1.2 Podfile 写法

在目标 App target 内添加（不要加到 test target）：

```ruby
platform :ios, '15.0'
use_frameworks!

target 'YourApp' do
  pod 'RixEngineAds', '~> 2.3.0'
end
```

如果 CocoaPods Trunk 不可用，或需要固定到某个发布 tag：

```ruby
pod 'RixEngineAds', :git => 'https://github.com/rixenginesdk/RixEngine-iOS-SDK.git', :tag => '2.3.0'
```

说明：

- `~> 2.3.0` 允许 2.3.x 补丁更新；要完全固定用 `'2.3.0'`。
- 2026-12-02 后官方 Trunk 只读，Git tag 方式仍可用；也可迁移 SPM。
- 不要写 `use_frameworks! :linkage => :static` 试图“静态化”这个动态 xcframework；按官方 `use_frameworks!` 即可。

### 1.3 安装

```bash
cd <工程根目录>
pod install --repo-update
```

成功后用 `<App>.xcworkspace` 构建，不要再用 `.xcodeproj`。

### 1.4 常见失败

**`Error in the HTTP2 framing layer`**

```bash
pod cache clean RixEngineAds --all
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.version GIT_CONFIG_VALUE_0=HTTP/1.1 pod install --repo-update
```

**`Multiple commands produce .../AlxAds.framework`**

工程里同时有手动嵌入的 `AlxAds.xcframework` 和 Pod。删除手动 reference（保留 Pod），或反过来，二选一。

**`No such module 'AlxAds'`**

- 是否打开的是 `.xcworkspace`？
- `Podfile` 的 target 是否是正在构建的 target？
- `use_frameworks!` 是否存在？
- 先 `pod deintegrate && pod install` 清理一次。

### 1.5 从 Pods 迁移到 SPM / 手动

```bash
pod deintegrate
rm -rf Pods Podfile.lock <App>.xcworkspace
```

然后按 SPM 或手动方式集成；注意保留用户自己的 Podfile 内容时不要直接删除整个文件。

---

## 2. Swift Package Manager

### 2.1 适用

- 宿主已是 SPM（`Package.swift`）或用户不想引入 CocoaPods。
- Xcode 16+。

### 2.2 Xcode 工程：脚本添加（推荐）

脚本依赖 Ruby 的 `xcodeproj` gem（安装 CocoaPods 时通常已带）：

```bash
ruby -e "require 'xcodeproj'; puts Xcodeproj::VERSION"   # 确认可用
ruby .agents/skills/rixengine-ads-ios-integration/scripts/add_spm_dependency.rb \
  --project <App>.xcodeproj \
  --target <AppTarget> \
  --version 2.3.0
```

默认值：

- URL：`https://github.com/rixenginesdk/RixEngine-iOS-SDK.git`
- Product：`RixEngineAds`
- 版本：`2.3.0`（upToNextMajorVersion）

脚本行为：

- 幂等：已存在同 URL 的 package reference / 同 product 时复用，不重复添加。
- 保存前备份 `project.pbxproj` 为 `project.pbxproj.bak-<timestamp>`。
- `--dry-run` 只打印将要做的事。
- 自动把 product 加入 target 的 Frameworks build phase（避免只加 package 不链接）。

添加后解析：

```bash
xcodebuild -project <App>.xcodeproj -scheme <Scheme> -resolvePackageDependencies
```

### 2.3 Xcode 工程：手工添加（脚本不可用时）

1. Xcode → **File → Add Package Dependencies…**
2. 输入：`https://github.com/rixenginesdk/RixEngine-iOS-SDK.git`
3. 依赖规则选 **Up to Next Major**，起始版本 `2.3.0`。
4. Add Package 时确认 **Add to Target** 选中主 App target，产品勾选 `RixEngineAds`。
5. 检查 Build Phases → Link Binary With Libraries 出现 `RixEngineAds`。
6. 代码里写 `import AlxAds`。

注意：Xcode 的包产品显示名是 `RixEngineAds`，但模块名是 `AlxAds`；两者不是笔误。

### 2.4 宿主本身是 Package.swift

```swift
// swift-tools-version: 5.9+
import PackageDescription

let package = Package(
    name: "YourApp",
    platforms: [.iOS(.v15)],
    dependencies: [
        .package(
            url: "https://github.com/rixenginesdk/RixEngine-iOS-SDK.git",
            from: "2.3.0"
        )
    ],
    targets: [
        .target(
            name: "YourApp",
            dependencies: [
                .product(name: "RixEngineAds", package: "rixengine-ios-sdk")
            ]
        )
    ]
)
```

`package:` 使用 SwiftPM 的 package identity，即仓库名小写 `rixengine-ios-sdk`；写 `RixEngine-iOS-SDK` 在多数 SwiftPM 版本也能解析，但小写更稳。

解析：

```bash
swift package resolve
```

### 2.5 常见失败

**`no library for this platform was found in .../AlxAds.xcframework`**

在 macOS target 上构建了 iOS-only 包。确认构建目标为 iOS（Xcode scheme/ destination 正确），不要用 `swift build` 默认的 macOS 目标。

**`Missing package product 'RixEngineAds'`**

- 包已添加但没加到 target；
- 或 Package.swift 的 `package:` identity 写错；
- 清 DerivedData / `File → Packages → Reset Package Caches` 后重试。

**`No such module 'AlxAds'`**

- 包解析成功但 target 没链接 product；
- 检查 target 的 Frameworks 阶段和 `package_product_dependencies`。

---

## 3. 手动 xcframework

### 3.1 适用

- 离线交付、无法使用包管理器、或用户明确要求。
- 注意：手动集成后不要再加 Pod/SPM，否则重复。

### 3.2 复制文件

```bash
mkdir -p <工程>/Frameworks
cp -R <SDK仓库>/Sources/AlxAds.xcframework <工程>/Frameworks/
```

### 3.3 Xcode 步骤

1. 把 `AlxAds.xcframework` 拖入 Project Navigator（勾选 **Copy items if needed**，加入主 App target）。
2. Target → **General → Frameworks, Libraries, and Embedded Content**：
   - `AlxAds.xcframework` 设为 **Embed & Sign**。
3. Build Phases 检查：
   - **Link Binary With Libraries** 有 `AlxAds.xcframework`；
   - **Embed Frameworks** 有 `AlxAds.xcframework`，Code Sign On Copy 勾选。
4. ObjC/混编：`OTHER_LDFLAGS` 加 `-ObjC`。

脚本方式：

```bash
ruby .agents/skills/rixengine-ads-ios-integration/scripts/add_xcframework.rb \
  --project <App>.xcodeproj \
  --target <AppTarget> \
  --framework <SDK仓库>/Sources/AlxAds.xcframework \
  --dest <工程>/Frameworks
```

脚本会复制、加 file reference、加 Link 阶段、加 Embed Frameworks 阶段并设置 `CodeSignOnCopy`，默认备份 pbxproj。目标位置已有同名 framework 时默认复用，升级时加 `--force` 覆盖。

### 3.4 常见失败

- 只拖进工程但没 Embed & Sign → 真机启动 `dyld: Library not loaded`。
- Link 阶段重复引用 → 重复符号。
- 同时保留手动 + Pod → `Multiple commands produce`。
- 模拟器架构缺失 → 确认使用的是 `AlxAds.xcframework`（含 arm64/x86_64 simulator 切片），不是某个 `.framework` 子目录。

---

## 4. 升级与旧版本迁移

### 4.1 升级 CocoaPods

```bash
pod update RixEngineAds --repo-update
```

检查 `Podfile.lock` 中 `RixEngineAds` 版本，重新构建。

### 4.2 升级 SPM

- Xcode：File → Packages → Update to Latest Package Versions。
- Package.swift：调整 `from:` / `.exact()`。
- 检查 `Package.resolved`。

### 4.3 从旧版/旧集成迁移

1. 记录旧版本与集成方式。
2. 删除旧 framework/Pod/SPM 引用（包括 Embed 阶段、`OTHER_LDFLAGS` 中旧路径）。
3. 清理 DerivedData。
4. 按新方式集成。
5. 检查适配器版本是否匹配（见 `mediation.md`）。

### 4.4 版本选择建议

- 新接入：`~> 2.3.0` 或 SPM `from: "2.3.0"`。
- 追求可复现：固定 `2.3.0` / `.exact("2.3.0")`，并提交 lockfile。
- 适配器与第三方 SDK 版本强相关；升级 SDK 时一并复验适配器（见 `mediation.md` 的版本矩阵）。

---

## 5. 安装后的快速验证

```bash
# CocoaPods
grep -n "RixEngineAds" Podfile.lock

# SPM
xcodebuild -project <App>.xcodeproj -scheme <Scheme> -resolvePackageDependencies
grep -n "RixEngineAds" <App>.xcodeproj/project.pbxproj

# 手动
ls <工程>/Frameworks/AlxAds.xcframework
```

然后再跑 `verify_integration.py` 和构建（见 `verification.md`）。

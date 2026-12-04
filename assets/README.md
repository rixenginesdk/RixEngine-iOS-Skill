# 模板与资源

| 文件 | 用途 |
| --- | --- |
| `Info.plist.fragment.plist` | ATT 文案 + SKAdNetworkItems（118 条，已按 ID 去重）+ LSApplicationQueriesSchemes（61 条）基线；用 `scripts/merge_info_plist.py` 合并 |
| `RixAdsConfig.swift` | Swift 配置模板（token/sid/appId/host/广告位） |
| `RixAdsConfig.h/.m` | Objective-C 配置模板 |

## Info.plist 合并

```bash
python3 .agents/skills/rixengine-ads-ios-integration/scripts/merge_info_plist.py --plist <App>/Info.plist --write
```

- 默认保留已有值，只补充缺失的 key / 数组元素。
- `--att-description "..."` 自定义 ATT 文案。
- `--host https://...` 设置 `RixEngineHost`。
- `--gad-app-id ca-app-pub-...` 设置 AdMob App ID。
- `--force` 才覆盖已有标量。
- 自动生成 `.bak-<timestamp>` 备份；二进制 plist 会保持二进制格式。

## 注意

- 模板里的 `YOUR_*` 必须替换；`verify_integration.py` 会把它们标为 warning。
- `SKAdNetworkItems` 只是 Demo 基线，发布前按广告网络最新列表更新。
- `LSApplicationQueriesSchemes` 只在国内电商/应用跳转广告需要，按需增删。

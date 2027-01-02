# MyClash (Personal Concord)

基于 [AIsouler/MyClash](https://github.com/AIsouler/MyClash) 的 Concord 脚本自动同步版，原作者：AIsouler。

## 个人定制内容
- AdBlock 组新增 `adblockmihomo` 规则集（217heidai/adblockfilters，8 小时更新）
- 放行京东图片域 `360buyimg.com`，避免被去广告规则误杀
- 全量版与精简版均启用 `EHentai` 分组（默认美国，由输出后处理注入）
- 全量版关闭 `TikTok` 分组（通过上游自带 TikTok 开关关闭，不生成其分组、规则集与规则）

## 自动同步机制
- 每小时第 17 分钟（或手动触发）从上游拉取
- 拉取后原样保留上游脚本，在末尾追加输出后处理包装（只改最终 Clash 配置，不碰上游源码），语法检查、测试通过后才提交
- 定制只依赖最终配置字段（`rules` / `rule-providers` / `proxy-groups`）；如上游输出结构变动导致测试失败，同步会报错停下并保留旧版
- 请勿直接修改 `Script/` 下的文件，下次同步会被覆盖；定制改在 `scripts/sync.py`

## 规则集与图标来源
- 分流规则集：appshubcc/bett-rules（第三方）
- 额外去广告规则集：217heidai/adblockfilters（第三方）
- 图标：AIsouler/MyClash
- 规则内容不需要本仓库维护，客户端按周期自动更新

## FlClash 脚本地址

### 全量版
```text
https://raw.githubusercontent.com/jasonz142/MyClash/main/Script/concordScript.js
```

### 精简版
```text
https://raw.githubusercontent.com/jasonz142/MyClash/main/Script/concordScriptLite.js
```

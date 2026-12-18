# data/external/ — X 收藏的 AI 动画

这里放在 X 上点赞 / 收藏的 AI 动画或二创动画（很多没有公开 prompt）。
每行一条 JSON（JSONL），文件 `x-likes.jsonl`。现在是空文件，站点会显示「待添加」。

## Schema

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `url` | string | 是 | 帖子链接，如 `https://x.com/<user>/status/<id>` |
| `author` | string | 是 | 作者 handle，如 `@someone` |
| `title` | string | 是 | 简短标题（自己起即可） |
| `tags` | string[] | 否 | 如 `["打斗", "sakuga"]`；站点筛选会用到 |
| `tools` | string[] | 否 | 已知的工具/模型（带版本），如 `["Kling 4.5"]`；不知道就 `[]` |
| `prompt` | string \| null | 否 | 作者公开的 prompt 原文；没有就 `null` |
| `notes_zh` | string | 否 | 中文备注：哪里做得好、可借鉴的打斗/镜头处理 |
| `added_at` | string | 是 | 添加日期 `YYYY-MM-DD` |

## 示例

```json
{"url": "https://x.com/example/status/123", "author": "@example", "title": "示例：剑斗动作短片", "tags": ["打斗"], "tools": [], "prompt": null, "notes_zh": "冲击帧和镜头切换值得参考", "added_at": "2026-12-18"}
```

添加后运行 `python3 scripts/build_site.py` 重新生成 `docs/`。

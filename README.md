# AI Anime Archive

追踪 AI 动画 / 打斗片段的 **prompt → 展示 → 复盘**：从 xQc 在 2026-12-16 Kick 直播 `SLOP CODDING` 中用 **Kling 4.5** 做的 7 部 anime 开始，之后可扩展到在 X 上收藏的 AI 动画。

- 网页：https://ssdhwww.github.io/ai-anime-archive/
- 第一批来源：[Kick VOD 2026-12-16](https://kick.com/xqc/videos/01a27b9c-cb78-77b5-b7ca-409f9e53b393)（anime 段落约 5:14–7:34）；备份：[官方 YouTube 剪辑](https://www.youtube.com/watch?v=TX7pBc03TPs)（剪过，时间戳与 Kick 不同）

## 数据说明

- 所有引用（`quote`）都来自 **Kick VOD 英文字幕（口述自动字幕）**，`source_type: "spoken_caption"`。它们是 xQc 口头说的内容，**不是**屏幕上打字的 prompt 原文，字幕里也有误识别（例如 Kling → `cling` / `claim` / `claying`）。
- 成品「展示」节点标 `visual_status: "caption_verified"`：时间点和评价是根据口述字幕确认的，没有逐帧核对画面。
- 链接统一用 Kick VOD + `?t=<秒>`，省去下载视频。Kick VOD 大约 1–2 周后可能失效，所以每个来源都预留了 `backup_youtube_url`。

## 目录结构

```
data/
  sources.json            直播来源：Kick VOD、日期、可选 YouTube 备份
  projects/*.json         每部作品一个文件（标题、标签、工具、摘要、要点、已发布切片）
  events.jsonl            时间线事件：setup / prompt / result / feedback / lesson
  lessons.json            首页 Key Lessons
  external/x-likes.jsonl  X 收藏的 AI 动画（目前为空）
  external/README.md      X 收藏条目的字段说明
scripts/
  scan_keywords.py        纯脚本关键词扫描，输出候选时间窗（零命中 = 空列表）
  build_site.py           生成 docs/ 静态站（只用 Python 标准库）
docs/                     GitHub Pages 发布目录（main 分支 /docs）
```

### events.jsonl 字段

| 字段 | 说明 |
|---|---|
| `id` | 事件 id |
| `project` | 作品 id，或 `overall`（整场准备 / 总结） |
| `source_id` | 对应 `data/sources.json` 里的来源 |
| `kind` | `setup` / `prompt` / `result` / `feedback` / `lesson` |
| `t_sec`, `t_label` | VOD 秒数与 `H:MM:SS` |
| `quote` | 口述字幕原文（英文） |
| `summary_zh` | 中文说明 |
| `tools` | 例如 `["Kling 4.5"]` |
| `source_type` | `spoken_caption` |
| `visual_status` | 仅展示节点：`caption_verified` |
| `verified` | 引用是否已对照存档字幕核对 |
| `kick_url` | 带 `?t=` 的 Kick 链接 |

## 添加内容

**新作品**：新建 `data/projects/<id>.json`（照抄现有文件），在 `data/events.jsonl` 追加该作品的事件，然后：

```bash
python3 scripts/build_site.py
git add -A && git commit -m "Add <project>" && git push
```

**X 收藏动画**：按 `data/external/README.md` 的字段，往 `data/external/x-likes.jsonl` 每行加一条 JSON，再运行 `build_site.py`。没有 prompt 时 `prompt` 填 `null`。

## 脚本

### scan_keywords.py

```bash
python3 scripts/scan_keywords.py path/to/captions_en.vtt.gz --compact
python3 scripts/scan_keywords.py path/to/stream_dir --out candidates.json
```

- 支持 `.vtt` / `.json` / `.txt`（可 `.gz`）或目录。目录里只扫字幕/转写文件，每个目录只取一条英文字幕（优先 VTT），避免重复计数。
- 关键词：`kling`、`cling`、`claying`、`unkling`、`claim` + 版本号（`claim four point five`）、`anime`、`impact frame(s)`、`martial arts`、`fight(ing) scene`、`sakuga`、`seedance`、`veo`、`higgsfield`。
- `animation` / `animated` 作为弱关键词：只记录在已有候选窗里，不单独开窗（游戏开发里常说 skeletal animation 等）。`--weak-opens-windows` 可改回。
- 相邻命中的 ±3 分钟（`--pad 180`）窗口重叠就合并；`--merge-gap` 可进一步合并。
- 零命中时输出 `"windows": []`，退出码 0。

### build_site.py

```bash
python3 scripts/build_site.py        # 生成 docs/
python3 -m http.server -d docs 8000  # 本地预览
```

## 低用量的每日检查

1. 每天用纯脚本拉取新结束直播的 Kick 字幕（不含 AI）。
2. `python3 scripts/scan_keywords.py <captions> --out candidates.json`。
3. 若 `windows` 为空：**直接结束，不调用 AI**。
4. 若有候选窗：只把候选窗前后的字幕交给 AI，整理成 `events.jsonl` 草稿（标 `verified: false`），人工确认后再写入、运行 `build_site.py` 并提交。
5. GitHub Pages 从 `main` 分支 `/docs` 发布，推送后自动更新。

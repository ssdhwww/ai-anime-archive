# AI Anime Archive

Full prompts and VOD links for AI anime works. It starts with the 7 anime xQc made with **Kling 4.5** on his 2026-12-16 Kick stream `SLOP CODDING`, and can be extended with AI animations liked on X.

- Site: https://ssdhwww.github.io/ai-anime-archive/
- Source: [Kick VOD 2026-12-16](https://kick.com/xqc/videos/01a27b9c-cb78-77b5-b7ca-409f9e53b393) (anime segment about 5:14-7:34). Backup: [official YouTube highlight](https://www.youtube.com/watch?v=TX7pBc03TPs) (edited, so its timestamps differ from the Kick VOD).

## About the prompts

Each prompt is xQc's **spoken narration**, reconstructed as one readable block from the Kick VOD English captions. It is not the text typed on screen. Only obvious caption errors were fixed (for example `cling` / `claim 4.5` -> `Kling 4.5`, `shown style` -> `shonen style`, `Asmond Gold` -> `Asmongold`). Where the captions drop words, the gap is marked with `...`, and words added only to keep a sentence readable are in `[brackets]`. Works with a major rework have `Prompt (v1)` and `Prompt (v2)`.

Kick VODs can expire after about 1-2 weeks, so each source also stores a YouTube link.

## Layout

```
data/
  sources.json            stream sources: Kick VOD, date, YouTube link
  projects/*.json         one file per work: title, tags, tools, prompt block(s), VOD links
  external/x-likes.jsonl  AI animations liked on X (empty for now)
  external/README.md      field list for X likes
scripts/
  scan_keywords.py        keyword scan of captions, outputs candidate time windows (no hits = empty list)
  build_site.py           builds the static site in docs/ (Python standard library only)
docs/                     GitHub Pages output
```

### Project file fields

| Field | Description |
|---|---|
| `id`, `order`, `title` | Work id, display order, title |
| `streamer`, `source_id`, `date` | Streamer, source in `sources.json`, stream date |
| `tools` | e.g. `["Kling 4.5"]` |
| `tags` | Any of `Fight`, `Sports`, `Story` (site filter) |
| `prompts[]` | `label` (`Prompt`, `Prompt (v1)`, `Prompt (v2)`, `Follow-up prompt`), `text` (paragraphs separated by a blank line), `vod` (`label`, `t_sec`, `url`), optional `links[]` |
| `results[]` | Result playback links: `label`, `t_sec`, `url` |
| `clips[]` | Optional published clips: `label`, `url` |

## Adding content

**New work:** add `data/projects/<id>.json` (copy an existing file), then:

```bash
python3 scripts/build_site.py
git add -A && git commit -m "Add <work>" && git push
```

**X likes:** add one JSON object per line to `data/external/x-likes.jsonl` using the fields in `data/external/README.md`, then run `build_site.py`.

## Scripts

### scan_keywords.py

```bash
python3 scripts/scan_keywords.py path/to/captions_en.vtt.gz --compact
python3 scripts/scan_keywords.py path/to/stream_dir --out candidates.json
```

- Accepts `.vtt` / `.json` / `.txt` (optionally `.gz`) or a directory. In a directory it only scans caption/transcript files and uses one English track per folder (VTT preferred).
- Keywords: `kling`, `cling`, `claying`, `unkling`, `claim` followed by a version (`claim four point five`), `anime`, `impact frame(s)`, `martial arts`, `fight(ing) scene`, `sakuga`, `seedance`, `veo`, `higgsfield`.
- `animation` / `animated` are weak keywords: recorded inside existing windows but they do not open windows by themselves (`--weak-opens-windows` changes this).
- Hits whose +/-3 minute windows (`--pad 180`) overlap are merged; `--merge-gap` can merge more.
- With zero hits it prints `"windows": []` and exits 0.

### build_site.py

```bash
python3 scripts/build_site.py        # writes docs/
python3 -m http.server -d docs 8000  # local preview
```

## Low-usage daily check

1. Fetch the Kick captions of newly finished streams with plain scripts (no AI).
2. Run `python3 scripts/scan_keywords.py <captions> --out candidates.json`.
3. If `windows` is empty, stop: no AI call.
4. If there are candidate windows, give only those caption ranges to an AI to draft new project files, review them, run `build_site.py`, and commit.
5. GitHub Pages serves `docs/`, so the site updates on push.

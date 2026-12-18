#!/usr/bin/env python3
"""Build the static AI Anime Archive site into docs/ (stdlib only).

Reads:
  data/sources.json            stream sources (Kick VOD + optional YouTube backup)
  data/projects/*.json         one file per work/project
  data/events.jsonl            prompt / result / feedback / lesson timeline
  data/lessons.json            key lessons strip (optional)
  data/external/x-likes.jsonl  X-liked AI animations (may be empty)

Writes:
  docs/index.html, docs/style.css, docs/app.js, docs/data.json, docs/.nojekyll

Usage: python3 scripts/build_site.py [--out docs]
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

KIND_ZH = {
    "setup": "准备",
    "prompt": "Prompt",
    "result": "展示",
    "feedback": "反馈",
    "lesson": "复盘",
}
FILTERS = ["全部", "打斗", "运动/竞技", "剧情", "翻车复盘"]


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_jsonl(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{n}: invalid JSON: {e}")
    return out


def e(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def kick_link(src, t):
    base = (src or {}).get("vod_url", "")
    return f"{base}?t={int(t)}" if base else "#"


def chip(src, t, label, prefix=""):
    return (f'<a class="chip" href="{e(kick_link(src, t))}" target="_blank" rel="noopener" '
            f'title="在 Kick VOD 打开 {e(label)}">{e(prefix)}▶ {e(label)}</a>')


def badges(items, cls):
    return "".join(f'<span class="badge {cls}">{e(x)}</span>' for x in items)


def render_event(ev, src):
    kind = ev.get("kind", "")
    parts = [f'<li class="ev ev-{e(kind)}" data-kind="{e(kind)}">']
    parts.append('<div class="ev-head">')
    parts.append(f'<span class="kind kind-{e(kind)}">{e(KIND_ZH.get(kind, kind))}</span>')
    parts.append(chip(src, ev["t_sec"], ev["t_label"]))
    parts.append(badges(ev.get("tools", []), "tool"))
    if ev.get("visual_status"):
        parts.append(f'<span class="badge verify" title="成品时间点根据口述字幕确认，未逐帧核对画面">{e(ev["visual_status"])}</span>')
    parts.append("</div>")
    parts.append(f'<p class="ev-sum">{e(ev.get("summary_zh", ""))}</p>')
    if ev.get("quote"):
        parts.append(f'<blockquote class="quote" lang="en">“{e(ev["quote"])}”'
                     f'<span class="src-type">{e(ev.get("source_type", "spoken_caption"))}</span></blockquote>')
    parts.append("</li>")
    return "".join(parts)


def render_project(p, events, sources):
    src = sources.get(p.get("source_id"))
    tags = list(p.get("tags", []))
    pid = p["id"]
    out = [f'<article class="card" id="{e(pid)}" data-tags="{e("|".join(tags))}">']
    out.append('<header class="card-head">')
    out.append(f'<div class="card-kicker">#{e(p.get("order", ""))} · {e(p.get("streamer", ""))}'
               + (f' · {e(src.get("date"))} {e(src.get("title"))}' if src else "") + "</div>")
    out.append(f'<h3 class="card-title">{e(p.get("title_zh"))}</h3>')
    if p.get("title_en"):
        out.append(f'<div class="card-sub" lang="en">{e(p["title_en"])}</div>')
    out.append('<div class="badges">' + badges(tags, "tag") + badges(p.get("tools", []), "tool"))
    if "start_t_sec" in p:
        out.append(chip(src, p["start_t_sec"], p["start_t_label"]))
    out.append("</div></header>")
    out.append(f'<p class="card-sum">{e(p.get("summary_zh", ""))}</p>')
    if p.get("key_takeaway_zh"):
        out.append(f'<p class="takeaway"><span>要点</span>{e(p["key_takeaway_zh"])}</p>')
    links = []
    for c in p.get("published_clips", []) or []:
        links.append(f'<a href="{e(c["url"])}" target="_blank" rel="noopener">已发布切片 · {e(c.get("platform", ""))}</a>')
    if src and src.get("backup_youtube_url"):
        links.append(f'<a href="{e(src["backup_youtube_url"])}" target="_blank" rel="noopener" '
                     f'title="{e(src.get("backup_youtube_note", ""))}">YouTube 备份（剪辑版，时间不同）</a>')
    if links:
        out.append('<div class="links">' + " · ".join(links) + "</div>")
    n = len(events)
    out.append(f'<details class="timeline" open><summary>Prompt → 展示 → 复盘（{n} 条）</summary>')
    out.append('<ol class="events">' + "".join(render_event(ev, src) for ev in events) + "</ol>")
    out.append("</details></article>")
    return "".join(out)


def render_lessons(lessons, events_by_id, sources):
    if not lessons:
        return ""
    out = ['<section class="lessons" id="lessons"><h2>Key Lessons · 关键复盘</h2><div class="lesson-grid">']
    for l in lessons:
        chips = []
        for eid in l.get("event_ids", []):
            ev = events_by_id.get(eid)
            if ev:
                chips.append(chip(sources.get(ev.get("source_id")), ev["t_sec"], ev["t_label"]))
        out.append(f'<div class="lesson"><h3>{e(l.get("title_zh"))}</h3><p>{e(l.get("text_zh"))}</p>'
                   f'<div class="chips">{"".join(chips)}</div></div>')
    out.append("</div></section>")
    return "".join(out)


def render_overall(events, sources):
    if not events:
        return ""
    out = ['<details class="overall" id="overall"><summary>整场准备与总结时间线（'
           f'{len(events)} 条）</summary><ol class="events">']
    for ev in events:
        out.append(render_event(ev, sources.get(ev.get("source_id"))))
    out.append("</ol></details>")
    return "".join(out)


def render_external(items):
    out = ['<section class="external" id="external" hidden><h2>X 收藏动画</h2>']
    if not items:
        out.append('<div class="empty"><p><strong>待添加</strong></p>'
                   '<p>这里会收集在 X 上点赞的 AI 动画 / 二创动画（很多没有公开 prompt）。'
                   '格式见仓库 <code>data/external/README.md</code>，往 <code>data/external/x-likes.jsonl</code> '
                   '每行加一条即可。</p></div>')
    else:
        out.append('<div class="xgrid">')
        for it in items:
            out.append('<article class="card xcard">')
            out.append(f'<h3 class="card-title"><a href="{e(it.get("url"))}" target="_blank" rel="noopener">{e(it.get("title"))}</a></h3>')
            out.append(f'<div class="card-sub">{e(it.get("author"))} · {e(it.get("added_at", ""))}</div>')
            out.append('<div class="badges">' + badges(it.get("tags", []) or [], "tag") + badges(it.get("tools", []) or [], "tool") + "</div>")
            if it.get("prompt"):
                out.append(f'<blockquote class="quote">{e(it["prompt"])}</blockquote>')
            else:
                out.append('<p class="noprompt">prompt：未公开</p>')
            if it.get("notes_zh"):
                out.append(f'<p class="card-sum">{e(it["notes_zh"])}</p>')
            out.append("</article>")
        out.append("</div>")
    out.append("</section>")
    return "".join(out)


def render_sources(sources):
    out = ['<section class="sources" id="sources"><h2>来源</h2><ul>']
    for s in sources.values():
        out.append(f'<li><strong>{e(s.get("streamer"))} · {e(s.get("date"))} {e(s.get("title"))}</strong>'
                   f'（{e(s.get("start_jst", ""))}） · <a href="{e(s.get("vod_url"))}" target="_blank" rel="noopener">Kick VOD</a>')
        if s.get("backup_youtube_url"):
            out.append(f' · <a href="{e(s["backup_youtube_url"])}" target="_blank" rel="noopener">YouTube 备份</a>'
                       f'<span class="muted">（{e(s.get("backup_youtube_note", ""))}）</span>')
        out.append(f'<br><span class="muted">anime 段落 {e(s.get("anime_range_label", ""))} · 引用来自 {e(s.get("caption_source", ""))}，'
                   '是口述字幕而非屏幕上打字的 prompt 原文。</span></li>')
    out.append("</ul></section>")
    return "".join(out)


CSS = r""":root{--bg:#0f1115;--panel:#171a21;--panel2:#1e222b;--text:#e8eaf0;--muted:#9aa3b2;--line:#2a2f3a;
--accent:#7c9cff;--prompt:#7c9cff;--result:#3ecf8e;--feedback:#f5b942;--lesson:#ff7ab6;--setup:#9aa3b2}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","Hiragino Sans","Noto Sans JP","Noto Sans SC",Roboto,sans-serif}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:1080px;margin:0 auto;padding:0 16px}
.hero{padding:32px 0 18px;border-bottom:1px solid var(--line);background:linear-gradient(180deg,#161a26,var(--bg))}
.hero h1{margin:0 0 6px;font-size:clamp(26px,5vw,40px);letter-spacing:.5px}
.hero p{margin:0;color:var(--muted);max-width:760px}
.hero .meta{margin-top:10px;font-size:13px;color:var(--muted)}
section{margin:26px 0}h2{font-size:20px;margin:0 0 12px}
.lesson-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.lesson{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--lesson);border-radius:10px;padding:12px 14px}
.lesson h3{margin:0 0 6px;font-size:16px}.lesson p{margin:0 0 8px;color:#cfd4de;font-size:14px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.toolbar{position:sticky;top:0;z-index:5;background:rgba(15,17,21,.92);backdrop-filter:blur(6px);border-bottom:1px solid var(--line);padding:10px 0}
.tabs,.filters{display:flex;gap:8px;flex-wrap:wrap}.tabs{margin-bottom:8px}
button.tab,button.f{border:1px solid var(--line);background:var(--panel);color:var(--text);border-radius:999px;padding:6px 14px;font-size:14px;cursor:pointer}
button.tab.on{background:var(--accent);border-color:var(--accent);color:#0b0d12;font-weight:600}
button.f.on{background:#2b3350;border-color:var(--accent)}
.cards{display:grid;gap:16px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}
.card-kicker{font-size:12px;color:var(--muted);letter-spacing:.3px}
.card-title{margin:2px 0 0;font-size:20px}.card-sub{color:var(--muted);font-size:13px}
.badges{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;align-items:center}
.badge{font-size:12px;border-radius:6px;padding:1px 7px;border:1px solid var(--line);color:#cfd4de;background:var(--panel2)}
.badge.tool{border-color:#3b4a7a;color:#b9c8ff}.badge.verify{border-color:#2f6b50;color:#8fe0bb}
.chip{display:inline-flex;align-items:center;gap:3px;font:600 12px/1 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
background:#20283a;border:1px solid #34405c;color:#c9d6ff;border-radius:6px;padding:4px 7px;white-space:nowrap}
.chip:hover{background:#2a3550;text-decoration:none}
.card-sum{margin:10px 0 6px;color:#d6dae3}
.takeaway{margin:6px 0;font-size:14px;color:#cfd4de}.takeaway span{display:inline-block;background:#3a2a3a;color:#ffb3d6;border-radius:5px;padding:0 6px;margin-right:6px;font-size:12px}
.links{font-size:13px;margin:4px 0 8px}
details.timeline>summary,details.overall>summary{cursor:pointer;color:var(--accent);font-size:14px;padding:6px 0}
ol.events{list-style:none;margin:6px 0 0;padding:0 0 0 14px;border-left:2px solid var(--line)}
.ev{position:relative;padding:6px 0 10px 10px}.ev::before{content:"";position:absolute;left:-21px;top:14px;width:10px;height:10px;border-radius:50%;background:var(--setup);border:2px solid var(--panel)}
.ev-prompt::before{background:var(--prompt)}.ev-result::before{background:var(--result)}.ev-feedback::before{background:var(--feedback)}.ev-lesson::before{background:var(--lesson)}
.ev-head{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.kind{font-size:12px;font-weight:700;border-radius:5px;padding:1px 7px;background:var(--panel2);color:var(--setup)}
.kind-prompt{color:#b9c8ff}.kind-result{color:#8fe0bb}.kind-feedback{color:#ffd98a}.kind-lesson{color:#ffb3d6}
.ev-sum{margin:4px 0}
.quote{margin:4px 0 0;padding:6px 10px;border-left:2px solid #3a4152;color:#aeb6c5;font-size:13.5px;background:#14171e;border-radius:0 6px 6px 0}
.src-type{display:inline-block;margin-left:8px;font-size:11px;color:#6f7787;font-family:ui-monospace,Menlo,monospace}
.overall{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:8px 16px;margin-top:16px}
.sources ul{padding-left:18px}.muted{color:var(--muted);font-size:13px}
.empty{background:var(--panel);border:1px dashed #3a4152;border-radius:12px;padding:20px;color:var(--muted)}
.xgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}.noprompt{color:var(--muted);font-size:13px}
code{background:var(--panel2);padding:1px 5px;border-radius:4px;font-size:13px}
footer{border-top:1px solid var(--line);margin-top:30px;padding:18px 0 30px;color:var(--muted);font-size:13px}
[hidden]{display:none!important}
@media (max-width:600px){.card{padding:13px}.hero{padding:22px 0 14px}ol.events{padding-left:12px}.ev{padding-left:6px}.ev::before{left:-19px}}
"""

JS = r"""(function(){
  var tabs=document.querySelectorAll('button.tab'),filters=document.querySelectorAll('button.f');
  var cards=document.querySelectorAll('#projects .card'),projects=document.getElementById('projects');
  var external=document.getElementById('external'),overall=document.getElementById('overall');
  var filterBar=document.getElementById('filterbar'),count=document.getElementById('count');
  var current='全部';
  function apply(){
    var shown=0;
    cards.forEach(function(c){
      var tags=(c.getAttribute('data-tags')||'').split('|');
      var ok=current==='全部'||tags.indexOf(current)>=0;
      c.hidden=!ok; if(ok) shown++;
    });
    if(count) count.textContent=shown+' / '+cards.length+' 个作品';
  }
  filters.forEach(function(b){b.addEventListener('click',function(){
    current=b.getAttribute('data-filter');
    filters.forEach(function(x){x.classList.toggle('on',x===b)});apply();
  });});
  tabs.forEach(function(t){t.addEventListener('click',function(){
    var v=t.getAttribute('data-tab');
    tabs.forEach(function(x){x.classList.toggle('on',x===t)});
    var isX=v==='x';
    external.hidden=!isX; projects.hidden=isX; filterBar.hidden=isX;
    if(overall) overall.hidden=isX;
    if(isX){history.replaceState(null,'','#external');}else{history.replaceState(null,'','#projects');}
  });});
  if(location.hash==='#external'){var x=document.querySelector('button.tab[data-tab="x"]'); if(x) x.click();}
  apply();
})();
"""


def build(out_dir):
    data = os.path.join(ROOT, "data")
    sources_doc = load_json(os.path.join(data, "sources.json"), {"sources": []})
    sources = {s["id"]: s for s in sources_doc.get("sources", [])}
    projects = [load_json(p) for p in sorted(glob.glob(os.path.join(data, "projects", "*.json")))]
    projects.sort(key=lambda p: (p.get("order", 999), p["id"]))
    events = load_jsonl(os.path.join(data, "events.jsonl"))
    events.sort(key=lambda ev: (ev.get("t_sec", 0), ev.get("id", "")))
    lessons = (load_json(os.path.join(data, "lessons.json"), {}) or {}).get("lessons", [])
    external = load_jsonl(os.path.join(data, "external", "x-likes.jsonl"))

    ids = {p["id"] for p in projects} | {"overall"}
    for ev in events:
        if ev.get("project") not in ids:
            raise SystemExit(f"event {ev.get('id')} references unknown project {ev.get('project')}")
        if ev.get("source_id") not in sources:
            raise SystemExit(f"event {ev.get('id')} references unknown source {ev.get('source_id')}")
    events_by_id = {ev["id"]: ev for ev in events}

    tabs = ('<div class="tabs" role="tablist">'
            '<button class="tab on" data-tab="projects">xQc 作品</button>'
            f'<button class="tab" data-tab="x">X 收藏动画（{len(external)}）</button></div>')
    fbar = ('<div class="filters" id="filterbar">'
            + "".join(f'<button class="f{" on" if f == "全部" else ""}" data-filter="{e(f)}">{e(f)}</button>' for f in FILTERS)
            + f'<span class="muted" id="count" style="align-self:center"></span></div>')

    cards = []
    for p in projects:
        cards.append(render_project(p, [ev for ev in events if ev.get("project") == p["id"]], sources))

    body = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Anime Archive</title>
<meta name="description" content="AI anime / fight-scene prompts, iterations and outputs, starting with xQc's Kling 4.5 anime session.">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="hero"><div class="wrap">
<h1>AI Anime Archive</h1>
<p>追踪 AI 动画 / 打斗片段的 prompt、迭代和成品：从 xQc 用 Kling 4.5 做的 anime 开始，之后扩展到 X 上收藏的 AI 动画。</p>
<div class="meta">{len(projects)} 个作品 · {len(events)} 条时间线事件 · 时间链接指向 Kick VOD 对应秒数 · 引用均为口述字幕（spoken_caption）</div>
</div></header>
<div class="toolbar"><div class="wrap">{tabs}{fbar}</div></div>
<main class="wrap">
{render_lessons(lessons, events_by_id, sources)}
<section id="projects"><h2>作品 · Prompt → 展示 → 复盘</h2><div class="cards">{''.join(cards)}</div>
{render_overall([ev for ev in events if ev.get('project') == 'overall'], sources)}
</section>
{render_external(external)}
{render_sources(sources)}
</main>
<footer><div class="wrap">数据：<a href="data.json">data.json</a> · <a href="https://github.com/ssdhwww/ai-anime-archive" target="_blank" rel="noopener">GitHub</a> · 成品节点标注 <code>caption_verified</code> 表示根据口述字幕确认，未逐帧核对画面。</div></footer>
<script src="app.js"></script>
</body>
</html>
"""
    os.makedirs(out_dir, exist_ok=True)
    files = {
        "index.html": body,
        "style.css": CSS,
        "app.js": JS,
        "data.json": json.dumps({"sources": list(sources.values()), "projects": projects,
                                 "events": events, "lessons": lessons, "external": external},
                                ensure_ascii=False, indent=2) + "\n",
        ".nojekyll": "",
    }
    for name, content in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(content)
    print(f"built {out_dir}: {len(projects)} projects, {len(events)} events, {len(external)} external items")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs"))
    args = ap.parse_args(argv)
    build(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

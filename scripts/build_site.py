#!/usr/bin/env python3
"""Build the static AI Anime Archive site into docs/ (stdlib only).

Reads:
  data/sources.json            stream sources (Kick VOD + optional YouTube link)
  data/projects/*.json         one file per work: full prompt block(s) + VOD links
  data/external/x-likes.jsonl  AI animations liked on X (may be empty)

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
FILTERS = ["All", "Fight", "Sports", "Story"]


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
            except json.JSONDecodeError as ex:
                raise SystemExit(f"{path}:{n}: invalid JSON: {ex}")
    return out


def e(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def link(url, text, cls="lnk"):
    return f'<a class="{cls}" href="{e(url)}" target="_blank" rel="noopener">{e(text)}</a>'


def prompt_block(p, idx):
    label = p.get("label") or "Prompt"
    paras = [x.strip() for x in (p.get("text") or "").split("\n\n") if x.strip()]
    body = "".join(f"<p>{e(x)}</p>" for x in paras)
    vod = p.get("vod") or {}
    links = []
    if vod.get("url"):
        links.append(link(vod["url"], f"{label} {vod.get('label', '')}".strip()))
    for x in p.get("links", []) or []:
        links.append(link(x["url"], x.get("label", "Link")))
    for q in p.get("search_queries", []) or []:
        links.append(f'<span class="search-q">Search: {e(q)}</span>')
    return (f'<div class="prompt"><div class="prompt-head"><span class="prompt-label">{e(label)}</span>'
            f'<button class="copy" type="button" aria-label="Copy {e(label)}">Copy</button></div>'
            f'<div class="prompt-text">{body}</div>'
            + (f'<div class="links">{" ".join(links)}</div>' if links else "")
            + "</div>")


def render_project(p, sources):
    src = sources.get(p.get("source_id"), {})
    tags = p.get("tags", []) or []
    meta = " \u00b7 ".join(x for x in [p.get("streamer"), ", ".join(p.get("tools", []) or []), p.get("date") or src.get("date")] if x)
    out = [f'<article class="work" id="{e(p["id"])}" data-tags="{e("|".join(tags))}">']
    out.append(f'<h2 class="title">{e(p.get("title"))}</h2>')
    out.append(f'<div class="meta">{e(meta)}</div>')
    for i, pr in enumerate(p.get("prompts", []) or []):
        out.append(prompt_block(pr, i))
    tail = []
    for r in p.get("results", []) or []:
        tail.append(link(r["url"], f"Result {r.get('label', '')}".strip()))
    for c in p.get("clips", []) or []:
        tail.append(link(c["url"], c.get("label", "Clip")))
    if tail:
        out.append(f'<div class="links tail">{" ".join(tail)}</div>')
    out.append("</article>")
    return "".join(out)


def render_external(items):
    out = ['<section id="xlikes" hidden>']
    if not items:
        out.append('<p class="empty">Nothing added yet.</p>')
    for it in items:
        tags = it.get("tags", []) or []
        out.append(f'<article class="work" data-tags="{e("|".join(tags))}">')
        out.append(f'<h2 class="title">{link(it.get("url", "#"), it.get("title", ""), "title-link")}</h2>')
        meta = " \u00b7 ".join(x for x in [it.get("author"), ", ".join(it.get("tools", []) or [])] if x)
        out.append(f'<div class="meta">{e(meta)}</div>')
        if it.get("prompt"):
            out.append(prompt_block({"label": "Prompt", "text": it["prompt"]}, 0))
        if it.get("notes"):
            out.append(f'<p class="notes">{e(it["notes"])}</p>')
        out.append(f'<div class="links tail">{link(it.get("url", "#"), "X post")}</div>')
        out.append("</article>")
    out.append("</section>")
    return "".join(out)


def render_sources(sources):
    parts = []
    for s in sources.values():
        seg = f'{e(s.get("streamer"))} \u00b7 {e(s.get("date"))} \u00b7 {e(s.get("title"))}: '
        seg += link(s.get("vod_url", "#"), "Kick VOD")
        if s.get("youtube_url"):
            seg += " \u00b7 " + link(s["youtube_url"], "YouTube highlight")
        parts.append(f"<p>{seg}</p>")
    return '<footer class="sources">' + "".join(parts) + "</footer>"


CSS = r""":root{--bg:#fff;--text:#1a1a1a;--muted:#8a8a8a;--line:#e8e8e8;--soft:#f7f7f7;--link:#1f5fbf}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:780px;margin:0 auto;padding:0 20px}
.top{padding:40px 0 18px}
.top h1{margin:0 0 14px;font-size:26px;font-weight:650;letter-spacing:-.01em}
.bar{display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;font-size:14px}
.tabs,.filters{display:flex;gap:4px}
button{font:inherit;cursor:pointer;background:none;border:0;color:var(--muted);padding:3px 8px;border-radius:6px}
button:hover{color:var(--text)}
button.on{color:var(--text);background:var(--soft);font-weight:600}
.filters{margin-left:auto}
.work{padding:34px 0;border-top:1px solid var(--line)}
.title{margin:0;font-size:20px;font-weight:650;line-height:1.35}
.meta{color:var(--muted);font-size:13px;margin:3px 0 14px}
.prompt{margin:0 0 14px}
.prompt-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
.prompt-label{font-size:13px;color:var(--muted)}
.copy{font-size:12.5px;border:1px solid var(--line);padding:2px 10px;color:#555;background:#fff}
.copy:hover{border-color:#ccc;color:#111}
.prompt-text{background:var(--soft);border:1px solid var(--line);border-radius:8px;padding:14px 16px;
 font:14.5px/1.7 ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;color:#222}
.prompt-text p{margin:0 0 .9em;white-space:pre-wrap;overflow-wrap:anywhere}
.prompt-text p:last-child{margin:0}
.links{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13.5px;margin-top:8px}
.links.tail{margin-top:4px}
.search-q{color:var(--muted)}
.notes{color:#444;font-size:14px}
.empty{color:var(--muted);padding:34px 0;border-top:1px solid var(--line)}
.sources{border-top:1px solid var(--line);padding:22px 0 48px;color:var(--muted);font-size:13px}
.sources p{margin:0}
[hidden]{display:none!important}
@media (max-width:520px){.wrap{padding:0 16px}.top{padding:28px 0 14px}.filters{margin-left:0;width:100%}.work{padding:26px 0}.prompt-text{padding:12px 13px;font-size:14px}}
"""

JS = r"""(function(){
  var tabs=document.querySelectorAll('button.tab'),filters=document.querySelectorAll('button.f');
  var works=document.getElementById('works'),xlikes=document.getElementById('xlikes');
  var current='All',tab='works';
  function apply(){
    var scope=tab==='works'?works:xlikes;
    scope.querySelectorAll('.work').forEach(function(c){
      var tags=(c.getAttribute('data-tags')||'').split('|');
      c.hidden=!(current==='All'||tags.indexOf(current)>=0);
    });
  }
  filters.forEach(function(b){b.addEventListener('click',function(){
    current=b.getAttribute('data-filter');
    filters.forEach(function(x){x.classList.toggle('on',x===b)});apply();
  });});
  tabs.forEach(function(t){t.addEventListener('click',function(){
    tab=t.getAttribute('data-tab');
    tabs.forEach(function(x){x.classList.toggle('on',x===t)});
    works.hidden=tab!=='works';xlikes.hidden=tab!=='xlikes';
    history.replaceState(null,'',tab==='xlikes'?'#xlikes':'#works');
    apply();
  });});
  function fallback(text){
    var ta=document.createElement('textarea');ta.value=text;ta.style.position='fixed';ta.style.opacity='0';
    document.body.appendChild(ta);ta.select();try{document.execCommand('copy');}catch(e){}document.body.removeChild(ta);
  }
  document.querySelectorAll('button.copy').forEach(function(b){
    b.addEventListener('click',function(){
      var box=b.closest('.prompt').querySelector('.prompt-text');
      var text=Array.prototype.map.call(box.querySelectorAll('p'),function(p){return p.textContent;}).join('\n\n');
      var done=function(){b.textContent='Copied';setTimeout(function(){b.textContent='Copy';},1400);};
      if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(done,function(){fallback(text);done();});}
      else{fallback(text);done();}
    });
  });
  if(location.hash==='#xlikes'){var x=document.querySelector('button.tab[data-tab="xlikes"]');if(x)x.click();}
})();
"""


def build(out_dir):
    data = os.path.join(ROOT, "data")
    sources = {s["id"]: s for s in load_json(os.path.join(data, "sources.json"), {"sources": []}).get("sources", [])}
    projects = [load_json(p) for p in sorted(glob.glob(os.path.join(data, "projects", "*.json")))]
    projects.sort(key=lambda p: (p.get("order", 999), p["id"]))
    external = load_jsonl(os.path.join(data, "external", "x-likes.jsonl"))
    for p in projects:
        if p.get("source_id") not in sources:
            raise SystemExit(f"project {p.get('id')} references unknown source {p.get('source_id')}")

    tabs = ('<div class="tabs"><button class="tab on" data-tab="works">xQc</button>'
            '<button class="tab" data-tab="xlikes">X Likes</button></div>')
    fbar = '<div class="filters">' + "".join(
        f'<button class="f{" on" if f == "All" else ""}" data-filter="{e(f)}">{e(f)}</button>' for f in FILTERS) + "</div>"

    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Anime Archive</title>
<meta name="description" content="Full prompts and VOD links for AI anime works, starting with xQc's Kling 4.5 anime session.">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><div class="wrap">
<h1>AI Anime Archive</h1>
<div class="bar">{tabs}{fbar}</div>
</div></header>
<main class="wrap">
<section id="works">{''.join(render_project(p, sources) for p in projects)}</section>
{render_external(external)}
{render_sources(sources)}
</main>
<script src="app.js"></script>
</body>
</html>
"""
    os.makedirs(out_dir, exist_ok=True)
    files = {
        "index.html": body,
        "style.css": CSS,
        "app.js": JS,
        "data.json": json.dumps({"sources": list(sources.values()), "projects": projects, "external": external},
                                ensure_ascii=False, indent=2) + "\n",
        ".nojekyll": "",
    }
    for name, content in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(content)
    print(f"built {out_dir}: {len(projects)} projects, {len(external)} X likes")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs"))
    args = ap.parse_args(argv)
    build(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

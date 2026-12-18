#!/usr/bin/env python3
"""Deterministic keyword scan for AI-anime / fight-scene segments in stream captions.

Usage:
  python3 scripts/scan_keywords.py CAPTIONS [CAPTIONS ...] [--out candidates.json]
                                  [--pad 180] [--merge-gap 0] [--min-hits 1]

CAPTIONS may be a file (.vtt, .vtt.gz, .json, .json.gz, .txt, .txt.gz) or a directory
(scanned recursively for those extensions). Output is JSON on stdout (and --out):

  {"inputs": [...], "keywords": [...], "total_hits": N, "windows": [
     {"file": ..., "start_sec": ..., "end_sec": ..., "start_label": "H:MM:SS",
      "end_label": ..., "hit_count": N, "keywords": {...}, "hits": [...]}]}

Nearby hits are merged when their +/-PAD windows overlap (default PAD = 180 s = 3 min),
and optionally when consecutive hits are within --merge-gap seconds. Zero hits gives
"windows": [] and exit code 0, so a daily job can skip any AI step.
Stdlib only, no network.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sys

KEYWORDS = [
    "kling", "cling", "claying", "unkling", "claim 4.5",
    "anime", "animes",
    "impact frame", "impact frames",
    "martial arts", "fight scene", "fighting scene", "sakuga",
    "seedance", "veo", "higgsfield", "igg's field", "higgs field",
]
# Weak keywords: generic words that also show up in game-dev talk ("skeletal animation").
# They are recorded inside windows but only OPEN a new candidate window when the window
# already has a strong hit nearby (see --weak-opens-windows to change this).
WEAK_KEYWORDS = ["animation", "animated"]


def _compile(kw):
    if kw == "claim 4.5":
        # "claim" is the normal English word; only count it as a Kling misrecognition
        # when a version number follows ("claim four point five", "claim 4.5").
        return re.compile(r"(?<![\w'])claims?\s+(?:4\.5|four(?:\s+point\s+five)?)(?![\w'])", re.IGNORECASE)
    esc = re.escape(kw).replace(r"\ ", r"\s+")
    plural = "" if kw.endswith("s") or " " in kw else "s?"
    return re.compile(r"(?<![\w'])" + esc + plural + r"(?![\w'])", re.IGNORECASE)


_PATTERNS = [(kw, _compile(kw), False) for kw in KEYWORDS] + \
            [(kw, _compile(kw), True) for kw in WEAK_KEYWORDS]

EXTS = (".vtt", ".vtt.gz", ".json", ".json.gz", ".txt", ".txt.gz")

TS_VTT = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})\s+-->")
TS_TXT = re.compile(r"^\[?(?:(\d+):)?(\d{1,2}):(\d{2})(?:[.,](\d+))?\]?\s+(.*)$")
TAG = re.compile(r"<[^>]+>")


def hms(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def read_text(path: str) -> str:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as f:
        return f.read()


def parse_vtt(text: str):
    """Return [(sec, text)]. Rolling captions repeat growing text; keep only new words."""
    cues = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = TS_VTT.match(lines[i].strip())
        if not m:
            i += 1
            continue
        h, mi, s, ms = m.groups()
        t = int(h or 0) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000
        body = []
        i += 1
        while i < len(lines) and lines[i].strip():
            body.append(TAG.sub("", lines[i]).strip())
            i += 1
        cues.append((t, " ".join(x for x in body if x)))
    # de-duplicate rolling captions: emit only the suffix not seen in the previous cue
    out = []
    prev = ""
    for t, txt in cues:
        if not txt or txt == prev:
            continue
        if prev and txt.startswith(prev):
            new = txt[len(prev):].strip()
        else:
            new = txt
        prev = txt
        if new:
            out.append((t, new))
    return out


def parse_txt(text: str):
    out = []
    for line in text.splitlines():
        m = TS_TXT.match(line.strip())
        if not m:
            continue
        h, mi, s, frac, body = m.groups()
        t = int(h or 0) * 3600 + int(mi) * 60 + int(s) + (float("0." + frac) if frac else 0)
        out.append((t, body))
    return out


def _json_items(obj):
    if isinstance(obj, dict):
        for key in ("segments", "captions", "cues", "lines", "transcript", "items", "results"):
            if isinstance(obj.get(key), list):
                return obj[key]
        return []
    return obj if isinstance(obj, list) else []


def parse_json(text: str):
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # maybe JSON lines
        items = []
        for line in text.splitlines():
            line = line.strip()
            if line:
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        data = items
    out = []
    for it in _json_items(data):
        if not isinstance(it, dict):
            continue
        t = None
        for key in ("start", "start_sec", "t", "t_sec", "offset", "time", "vod_sec", "seconds"):
            if key in it:
                v = it[key]
                if isinstance(v, (int, float)):
                    t = float(v)
                elif isinstance(v, str):
                    m = TS_TXT.match(v.strip() + " x")
                    if m:
                        h, mi, s, frac, _ = m.groups()
                        t = int(h or 0) * 3600 + int(mi) * 60 + int(s)
                if t is not None:
                    break
        if t is None and "start_ms" in it:
            t = float(it["start_ms"]) / 1000
        body = ""
        for key in ("text", "content", "caption", "line"):
            if isinstance(it.get(key), str):
                body = it[key]
                break
        if t is not None and body:
            out.append((t, TAG.sub("", body)))
    return out


def load_captions(path: str):
    text = read_text(path)
    low = path.lower()
    if low.endswith((".vtt", ".vtt.gz")) or text.lstrip().startswith("WEBVTT"):
        return parse_vtt(text)
    if low.endswith((".json", ".json.gz")):
        return parse_json(text)
    return parse_txt(text)


CAPTION_NAME = re.compile(r"(caption|transcript|subtitle)", re.IGNORECASE)
JA_NAME = re.compile(r"(^|[_.-])ja([_.-]|$)", re.IGNORECASE)


def collect_files(paths, include_translated=False):
    """Files given explicitly are always scanned. For directories, only caption/transcript
    files are scanned, and translated tracks (e.g. captions_ja / transcript.txt next to
    transcript_en.txt) are skipped unless include_translated is set, so the same speech is
    not counted twice."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            found = []
            for root, dirs, names in os.walk(p):
                dirs.sort()
                for n in sorted(names):
                    if n.lower().endswith(EXTS) and CAPTION_NAME.search(n):
                        found.append(os.path.join(root, n))
            if not include_translated:
                ens = [f for f in found if re.search(r"(^|[_.-])en([_.-]|$)", os.path.basename(f), re.I)]
                if ens:
                    dirs_with_en = {os.path.dirname(f) for f in ens}
                    found = [f for f in found if f in ens or os.path.dirname(f) not in dirs_with_en]
                found = [f for f in found if not JA_NAME.search(os.path.basename(f))]
                # one English track per directory: prefer the VTT (word-level cues) over txt
                by_dir = {}
                for f in found:
                    by_dir.setdefault(os.path.dirname(f), []).append(f)
                picked = []
                for d in sorted(by_dir):
                    fs = by_dir[d]
                    vtts = [f for f in fs if ".vtt" in os.path.basename(f).lower()]
                    picked.extend(vtts if vtts else fs[:1] if len(fs) == 1 else
                                  [f for f in fs if f.endswith((".txt", ".txt.gz"))][:1] or fs[:1])
                found = picked
            files.extend(found)
        else:
            files.append(p)
    return files


def find_hits(cues):
    hits = []
    for t, txt in cues:
        found = []
        for kw, pat, weak in _PATTERNS:
            n = len(pat.findall(txt))
            if n:
                found.append((kw, weak))
        if found:
            strong = any(not weak for _, weak in found)
            hits.append({"t_sec": round(t, 3), "t_label": hms(t), "text": txt,
                         "keywords": sorted({k for k, _ in found}), "strong": strong})
    return hits


def merge_windows(hits, pad: float, merge_gap: float, weak_opens_windows: bool = False):
    """Cluster hits: a hit joins the current window when it is within 2*pad (overlapping
    +/-pad windows) or within merge_gap seconds of the previous hit in that window.
    Weak-only hits extend a window opened by a strong hit but do not open windows
    themselves unless weak_opens_windows is True."""
    windows = []
    limit = 2 * pad + max(0.0, merge_gap)
    for h in hits:
        t = h["t_sec"]
        if windows and t - windows[-1]["_last_hit"] <= limit + 1e-9:
            w = windows[-1]
            w["hits"].append(h)
            w["_last_hit"] = t
            w["end_sec"] = max(w["end_sec"], t + pad)
            continue
        if not h["strong"] and not weak_opens_windows:
            continue
        windows.append({"start_sec": max(0.0, t - pad), "end_sec": t + pad,
                        "_last_hit": t, "hits": [h]})
    for w in windows:
        w.pop("_last_hit", None)
        w["start_sec"] = round(w["start_sec"], 3)
        w["end_sec"] = round(w["end_sec"], 3)
        w["start_label"] = hms(w["start_sec"])
        w["end_label"] = hms(w["end_sec"])
        w["hit_count"] = len(w["hits"])
        w["strong_hit_count"] = sum(1 for h in w["hits"] if h["strong"])
        counts = {}
        for h in w["hits"]:
            for k in h["keywords"]:
                counts[k] = counts.get(k, 0) + 1
        w["keywords"] = dict(sorted(counts.items()))
        w["first_hit_label"] = w["hits"][0]["t_label"]
        w["last_hit_label"] = w["hits"][-1]["t_label"]
    return windows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("captions", nargs="+", help="caption file(s) or directory")
    ap.add_argument("--out", help="write JSON result to this file")
    ap.add_argument("--pad", type=float, default=180.0, help="seconds before/after each hit (default 180)")
    ap.add_argument("--merge-gap", type=float, default=0.0,
                    help="also merge hits at most this many seconds apart (default 0 = only overlapping padded windows)")
    ap.add_argument("--min-hits", type=int, default=1, help="drop windows with fewer hits")
    ap.add_argument("--compact", action="store_true", help="omit per-hit details from output")
    ap.add_argument("--weak-opens-windows", action="store_true",
                    help="let weak keywords (animation) open candidate windows on their own")
    ap.add_argument("--include-translated", action="store_true",
                    help="when scanning a directory, also scan translated caption tracks (ja)")
    args = ap.parse_args(argv)

    result = {"inputs": [], "keywords": KEYWORDS, "weak_keywords": WEAK_KEYWORDS,
              "pad_sec": args.pad, "total_hits": 0, "strong_hits": 0, "windows": []}
    for path in collect_files(args.captions, args.include_translated):
        try:
            cues = load_captions(path)
        except OSError as e:
            print(f"scan_keywords: cannot read {path}: {e}", file=sys.stderr)
            return 2
        hits = find_hits(cues)
        wins = [w for w in merge_windows(hits, args.pad, args.merge_gap, args.weak_opens_windows)
                if w["hit_count"] >= args.min_hits]
        for w in wins:
            w["file"] = path
            if args.compact:
                w.pop("hits", None)
        strong = sum(1 for h in hits if h["strong"])
        result["inputs"].append({"file": path, "cue_count": len(cues), "hit_count": len(hits),
                                 "strong_hit_count": strong})
        result["total_hits"] += len(hits)
        result["strong_hits"] += strong
        result["windows"].extend(wins)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    # summary for shell automation: exit 0 always on success; windows == [] means "skip AI"
    print(f"scan_keywords: {len(result['windows'])} candidate window(s), "
          f"{result['strong_hits']} strong hit(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

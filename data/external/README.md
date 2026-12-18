# data/external: AI animations liked on X

This folder holds AI animations / fan animations liked on X (many have no public prompt).
One JSON object per line (JSONL) in `x-likes.jsonl`. The file is empty for now; the site shows "Nothing added yet".

## Schema

| Field | Type | Required | Description |
|---|---|---|---|
| `url` | string | yes | Post link, e.g. `https://x.com/<user>/status/<id>` |
| `author` | string | yes | Author handle, e.g. `@someone` |
| `title` | string | yes | Short title |
| `tags` | string[] | no | Any of `Fight`, `Sports`, `Story` (used by the site filter), plus free tags |
| `tools` | string[] | no | Known tools/models with version, e.g. `["Kling 4.5"]`; `[]` if unknown |
| `prompt` | string \| null | no | The prompt published by the author; `null` if none |
| `notes` | string | no | Optional short note |
| `added_at` | string | yes | Date added, `YYYY-MM-DD` |

## Example

```json
{"url": "https://x.com/example/status/123", "author": "@example", "title": "Sword fight short", "tags": ["Fight"], "tools": [], "prompt": null, "notes": "", "added_at": "2026-12-18"}
```

After adding entries, run `python3 scripts/build_site.py` to regenerate `docs/`.

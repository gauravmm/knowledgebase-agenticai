# Data Layout

On-disk layout for the workshop corpus, indexes, and supporting scripts.

By-stage at the top level, per-corpus underneath. The active build is
the workshop-only subset described in the workshop docs.

Status: current workshop layout.

---

## Tree

```text
data/
  raw/
    ai_index/
      2026/
        report.pdf
        manifest.json
    consulting/
      <slug>/
        report.pdf
        manifest.json
    epoch_models/
      notable_ai_models.csv
      documentation.html
      manifest.json
    essays/
      <slug>/
        page.html
        manifest.json
    lecturer/
      lectures/<year>-<slug>/
        manifest.json
        slides.pdf|slides.pptx
    memes/
      <hash>.json
      <image file>
    owid/
      artificial-intelligence.html
      manifest.json
    regulation/
      <slug>/
        ...
    vendors/
      <slug>/
        ...
    youtube/
      <video_id>/
        info.json
        subs.<lang>.vtt
        manifest.json

  processed/
    ai_index/2026.chunks.jsonl
    consulting/*.chunks.jsonl
    epoch_models/notable.chunks.jsonl
    essays/*.chunks.jsonl
    lecturer/lectures/<slug>.chunks.jsonl
    memes/memes.chunks.jsonl
    owid/artificial-intelligence.chunks.jsonl
    regulation/*.chunks.jsonl
    vendors/*.chunks.jsonl
    youtube/*.chunks.jsonl

  index/
    bm25/
    dense/
    chunk_meta.parquet
    manifest.json

  cache/
    embeddings/
    expected-files.txt

  exports/
    index_<date>.tar.zst
    manifest.json

scripts/
  fetch/
    active fetchers only
  process/
    active processors only
  index/
    build_bm25.py
    build_dense.py
    build_meta.py
    package.py

lecture_knowledge/
  collect_all.py
  process_all.py
  retrieve.py
  mcp_server.py

spec/
  ROUGH.md
  SOURCES.md
  LAYOUT.md
```

---

## Conventions

- `raw/` is the source of truth. Re-fetches update the per-doc
  `manifest.json` and payload files in place.
- `processed/` is one JSONL per corpus/doc, schema-stable.
- `chunk_meta.parquet` is row-aligned with FAISS, so the vector store
  stays metadata-free and rebuilds are fast.
- Corpus directories are flat and descriptive. The category letters in
  `SOURCES.md` are just a spec aid.
- `exports/` is what downstream consumers load. They never read
  `processed/` or `index/` directly.

---

## Per-corpus manifest schema

```json
{
  "corpus": "youtube",
  "doc_id": "dQw4w9WgXcQ",
  "source_url": "https://youtu.be/dQw4w9WgXcQ",
  "fetched_at": "2026-04-28T14:02:11Z",
  "published_at": "2024-09-12T00:00:00Z",
  "license": "youtube-tos",
  "files": [
    {"path": "subs.en.vtt", "sha256": "…", "bytes": 48211},
    {"path": "info.json", "sha256": "…", "bytes": 1834}
  ],
  "notes": "manual subs only; auto-captions skipped per SOURCES.md F3"
}
```

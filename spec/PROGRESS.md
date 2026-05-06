# Progress

Snapshot of the workshop build. The active corpus set is defined by the
workshop docs and the fetch/process scripts.

Last updated: 2026-05-06.

---

## Current Build

- 10 active corpora.
- 4,167 chunks in the latest packaged build.
- Current corpus counts:
  - lecturer/lectures: 615
  - memes: 40
  - ai_index: 501
  - epoch_models: 261 (was 1,209 — filtered to frontier + 2024+ industry)
  - consulting: 348 (was 258 — Ben Evans 2025 Autumn slide deck added)
  - essays: 377 (was 249 — Anthropic agents primer + 5 Economic Index
    reports + 7 MCP spec pages + SWE-bench / GAIA + Klarna case study)
  - vendors: 309 (was 418 — OpenRouter filtered to major providers)
  - youtube: 1,436 (was 1,215 — added 9 workshop videos)
  - regulation: 274 (was 386 — EU AI Act filtered to core articles + annexes)
  - owid: 6

The default pipeline now only fetches, processes, and packages these
workshop sources.

---

## Completed

- `lecture_knowledge/collect_all.py` trimmed to the active fetch stages.
- `lecture_knowledge/process_all.py` trimmed to the active process stages.
- The process layer was trimmed to the active workshop corpus.
- The root docs now describe the workshop-only scope instead of the old
  business-school appendix set.
- The prune sweep completed successfully and the current bundle was
  rebuilt cleanly.
- The source mix was expanded again with OWID, two extra consulting
  reports, and a broader essay slice including a16z, NFX, Stratechery,
  Bessemer, and Asianometry.
- Workshop-targeted source expansion on 2026-05-06: added the
  Anthropic "Building Effective Agents" essay (the canonical agentic
  patterns primer), 5 Anthropic Economic Index reports (labor-market
  framing), 7 MCP spec/docs pages (intro, architecture, server / client
  concepts, design principles, security best practices, clients list)
  via a new `kind: "markdown"` mode on `essays.py` that fetches Mintlify
  `.md` companion endpoints, the SWE-bench README and GAIA arXiv
  abstract (agent capability benchmarks), the Klarna AI-assistant press
  release (enterprise case study), and Ben Evans' Autumn 2025 "AI eats
  the world" slide deck (90-page PDF) under the consulting corpus.
  Citations on the markdown sources point to the rendered HTML page
  (via a new optional `citation_url` field), not the `.md` endpoint.
- Workshop-targeted ingest pass on 2026-05-06: added 9 YouTube videos
  (Stanford Leadership Forum on AI workforce, a16z agentic + reorg
  talks, OpenAI 800M-user, Stanford GSB student talks on sustainability
  / materials, Stanford × Air Force AI copilots study, Jensen +
  Khanna). Same pass pruned the long tail: Epoch notable models
  filtered to `Frontier model == True` plus 2024+ industry models
  with significant-use / training-cost notability; OpenRouter catalog
  filtered to ~14 major providers; EU AI Act trimmed to the
  load-bearing articles (1, 3, 5, 6, 8-16, 26, 50-56, 99) and
  annexes (I, III, IV, XI, XII); 4 Asianometry niche-hardware
  essays removed.

---

## Active Sources

- **Lecturer corpus** - the workshop backbone.
- **Memes** - kept in full.
- **AI Index 2026** - macro AI context and benchmarks.
- **Epoch notable models** - model capability and compute/cost facts.
- **Consulting reports** - narrow enterprise-adoption slice.
- **OWID** - chart-first macro overview.
- **Essays** - curated strategy / product / deployment / hardware
  economics subset.
- **Vendors** - pricing and model catalog sources.
- **YouTube** - curated explainers, talks, and interviews.
- **Regulation** - safety, governance, and policy material.

---

## Working Notes

- `uv run collect-all` and `uv run process-all` are the main corpus
  orchestration commands.
- `uv run rebuild` chains rechunking, index build, and packaging.
- `uv run public-clean --apply` removes rebuildable bulk payloads
  before a public push.
- `uv run expected-files` writes the local inventory of files that
  should exist after fetch + process.

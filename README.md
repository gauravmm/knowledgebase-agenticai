# lecture-knowledge

A curated workshop corpus for an agentic AI lecture / workshop. This
repo only owns the **library** — the chat layer (Telegram bot, model,
conversation state) is a separate workstream and not documented here.

The active source set is the workshop-only corpus described across the
root docs and encoded directly in the fetch/process scripts. If the bot
cites a source, this is where that document or media file lives.

---

## What's in the workshop corpus

The active corpus is now intentionally smaller and centered on
agentic-AI teaching value:

- **AI Index 2026** for macro AI context and benchmarks.
- **Epoch notable AI models** for model capability, compute, and cost.
- **OWID's AI topic page** for a compact visual summary of the same
  macro story.
- **AI regulation** for governance, safety, and policy.
- **Vendor pricing** for model comparisons and practical tradeoffs.
- **The lecturer's slide decks** for the workshop backbone.
- **Memes** for the light-touch teaching layer.
- **Selected consulting reports** for enterprise adoption framing.
- **Selected essays** for strategy, product, deployment, and hardware
  economics thinking.
- **Selected YouTube talks** for explainers and canonical interviews.

---

## How to read citations

The bot renders sources as short labels — for example:

- `[NVDA 10-K FY26 / Item 7]` — the MD&A section of NVIDIA's most
  recent 10-K
- `[McKinsey State of AI 2025, p.14]` — page 14 of that PDF
- `[Karpathy "Intro to LLMs", 12:45]` — that video at 12 min 45 sec
- `[Sequoia: AI Ascent 2026 Keynote]` — the linked talk
- `[Bezos 1997 letter]` — the original Day-1 letter

Tapping or clicking the source label opens the original document.
Quotes are short and attributed; we don't redistribute body text in
bulk. If the bot makes a strong claim, it should always cite a source
— if it doesn't, that's a sign you should push back ("show me where
that comes from").

## What dates apply

Most of the library was last refreshed on **2026-05-06**. The
underlying documents have their own publication dates (e.g., the
NVIDIA 10-K was filed in early 2026 and reflects FY ending January
2026). When recency matters, ask the bot to tell you when the source
was published — it tracks that.

The bot doesn't know about events after the refresh date. If you're
asking about something that broke this morning, it can't help.

## Public Repo Workflow

If this repo is pushed to a public Git host, the intended workflow is:

1. Run `uv run public-clean --apply` to remove rebuildable bulk payloads
   from quote-only corpora while keeping the manifests and fetch scripts.
2. Commit that cleaned state.
3. Any user who wants the full local corpus can then run:
   `uv run collect-all`, `uv run process-all`, `uv run rebuild`.

If you want a flat checklist of the corpus files that should exist
locally after fetch + process, run `uv run expected-files`. It writes
an ignored inventory to `data/cache/expected-files.txt` and
intentionally leaves out `*.rechunked.jsonl` sidecars.

The public-safe profile now aligns with the workshop prune: only the
selected workshop sources above remain in the active build, and the old
business-school appendices are no longer part of the default corpus.

## License

The repository's original software and repo-authored documentation are
licensed under [MIT](LICENSE).

Corpus content is not uniformly MIT-licensed. Material under `data/raw/`
and `data/processed/` keeps its own licensing and usage rules, recorded
in the relevant manifests. See [LICENSES.md](LICENSES.md) for the split
between original code/docs and mixed-license source material.

## What's *not* in here

The bot is restricted to this curated library — it doesn't browse the
open web by default. So it generally can't answer:

- Real-time numbers (stock prices, today's funding rounds, breaking
  news).
- Detailed technical questions outside the AI / business space
  (biotech specifics, low-level systems engineering, etc.).
- Questions about specific people unless they appear in one of the
  source documents (founder bios, exec career arcs).
- Anything paywalled — Harvard Business Review, full Stratechery
  paid posts, premium consulting bundles, etc.

For lookups that the library can't answer, the bot may fall back to
an external search tool. Treat those answers with extra skepticism;
they're not curated and may include errors.

## A note on the AI-generated content here

The bot uses a language model on top of this library. It will
sometimes summarize incorrectly, miss nuance, or sound more confident
than it should. This is a known limitation of the technology — the
whole point of the lecture is to discuss it openly.

When in doubt:

1. Ask the bot to **show its sources**.
2. Click through to the original document.
3. Form your own view from the source text, not the summary.

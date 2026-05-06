"""Download the C2 (VC essays + lecturer reading list) and C3 (Stratechery
free Articles) essay corpus per spec/SOURCES.md.

Each essay lands at:
    data/raw/essays/<slug>/page.html
    data/raw/essays/<slug>/manifest.json

Same browser-headers approach as scripts/fetch/consulting.py — many of
these sites have WAFs that drop bare curl. HTTP/2 default; --compressed
handles gzip transparently.

Re-run is idempotent: if the on-disk page.html sha256 already matches
the just-downloaded bytes, we leave the file in place. The manifest is
always rewritten to reflect on-disk state.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

RAW = Path("data/raw/essays")

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    # Sec-Fetch-* + Upgrade-Insecure-Requests are required by some
    # WAFs (6startupstages.com returns 403 without them).
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}

# Essay catalog. Fields per entry:
#   url             — canonical URL to fetch
#   title           — display title (best-effort; processor may override
#                     from <title>/h1 if missing)
#   author          — comma-separated author list
#   publisher       — the brand the bot will cite
#   category        — vc | stratechery | lecturer_reading_list |
#                     vendor_research | agent_spec | benchmark | case_study
#   published_at    — yyyy-mm or yyyy-mm-dd if known
#   kind            — "html" (default) extracts prose via bs4; "markdown"
#                     fetches raw markdown bytes and saves as page.md
#   citation_url    — optional override for the public-facing URL stored
#                     as source_url in the manifest. Defaults to `url`.
#                     Use when `url` is a raw/.md endpoint but the public
#                     page lives at a different rendered URL.
ESSAYS: dict[str, dict] = {
    # ---------------- Sequoia ----------------
    "sequoia-generative-ai-creative-new-world-2022": {
        "url": "https://www.sequoiacap.com/article/generative-ai-a-creative-new-world/",
        "title": "Generative AI: A Creative New World",
        "author": "Sonya Huang, Pat Grady",
        "publisher": "Sequoia Capital",
        "category": "vc",
        "published_at": "2022-09",
    },
    "sequoia-generative-ai-act-two-2023": {
        "url": "https://www.sequoiacap.com/article/generative-ai-act-two/",
        "title": "Generative AI's Act Two",
        "author": "Sonya Huang, Pat Grady",
        "publisher": "Sequoia Capital",
        "category": "vc",
        "published_at": "2023-09",
    },
    "sequoia-ais-600b-question-2024": {
        "url": "https://www.sequoiacap.com/article/ais-600b-question/",
        "title": "AI's $600B Question",
        "author": "David Cahn",
        "publisher": "Sequoia Capital",
        "category": "vc",
        "published_at": "2024-06",
    },
    "sequoia-ai-ascent-2025": {
        "url": "https://www.sequoiacap.com/article/ai-ascent-2025/",
        "title": "AI Ascent 2025",
        "author": "Sequoia Team",
        "publisher": "Sequoia Capital",
        "category": "vc",
        "published_at": "2025-05",
    },
    "sequoia-2026-this-is-agi": {
        "url": "https://www.sequoiacap.com/article/2026-this-is-agi/",
        "title": "2026: This Is AGI",
        "author": "Pat Grady, Sonya Huang",
        "publisher": "Sequoia Capital",
        "category": "vc",
        "published_at": "2026-01",
    },
    # ---------------- a16z ----------------
    "a16z-new-business-of-ai-2020": {
        "url": "https://a16z.com/the-new-business-of-ai-and-how-its-different-from-traditional-software/",
        "title": "The New Business of AI (and How It's Different From Traditional Software)",
        "author": "Martin Casado et al.",
        "publisher": "Andreessen Horowitz (a16z)",
        "category": "vc",
        "published_at": "2020-02",
    },
    "a16z-who-owns-the-generative-ai-platform-2023": {
        "url": "https://a16z.com/who-owns-the-generative-ai-platform/",
        "title": "Who Owns the Generative AI Platform?",
        "author": "Matt Bornstein, Guido Appenzeller, Martin Casado",
        "publisher": "Andreessen Horowitz (a16z)",
        "category": "vc",
        "published_at": "2023-01",
    },
    "a16z-ai-will-save-the-world-2023": {
        "url": "https://a16z.com/ai-will-save-the-world/",
        "title": "Why AI Will Save the World",
        "author": "Marc Andreessen",
        "publisher": "Andreessen Horowitz (a16z)",
        "category": "vc",
        "published_at": "2023-06",
    },
    "a16z-empty-promise-data-moats-2019": {
        "url": "https://a16z.com/the-empty-promise-of-data-moats/",
        "title": "The Empty Promise of Data Moats",
        "author": "Martin Casado, Peter Lauten",
        "publisher": "Andreessen Horowitz (a16z)",
        "category": "vc",
        "published_at": "2019-05",
    },
    "a16z-taming-the-tail-2020": {
        "url": "https://a16z.com/taming-the-tail-adventures-in-improving-ai-economics/",
        "title": "Taming the Tail: Adventures in Improving AI Economics",
        "author": "Martin Casado",
        "publisher": "Andreessen Horowitz (a16z)",
        "category": "vc",
        "published_at": "2020-08",
    },
    "a16z-economic-case-genai-2023": {
        "url": "https://a16z.com/the-economic-case-for-generative-ai/",
        "title": "The Economic Case for Generative AI",
        "author": "Martin Casado",
        "publisher": "Andreessen Horowitz (a16z)",
        "category": "vc",
        "published_at": "2023-10",
    },
    "a16z-economic-case-genai-and-foundation-models": {
        "url": "https://a16z.com/the-economic-case-for-generative-ai-and-foundation-models/",
        "title": "The Economic Case for Generative AI and Foundation Models",
        "author": "a16z",
        "publisher": "Andreessen Horowitz (a16z)",
        "category": "vc",
        "published_at": None,
    },
    # ---------------- NFX ----------------
    "nfx-generative-ai-begins-2022": {
        "url": "https://www.nfx.com/post/generative-tech",
        "title": "Generative AI Begins",
        "author": "James Currier",
        "publisher": "NFX",
        "category": "vc",
        "published_at": "2022-10",
    },
    "nfx-5-layer-generative-tech-stack": {
        "url": "https://www.nfx.com/post/generative-ai-tech-5-layers",
        "title": "The 5-Layer Generative Tech Stack",
        "author": "NFX",
        "publisher": "NFX",
        "category": "vc",
        "published_at": "2023",
    },
    "nfx-ai-workforce-is-here": {
        "url": "https://www.nfx.com/post/ai-workforce-is-here",
        "title": "The AI Workforce is Here",
        "author": "NFX",
        "publisher": "NFX",
        "category": "vc",
        "published_at": "2024",
    },
    # ---------------- Benedict Evans ----------------
    "benedict-evans-building-ai-products-2024": {
        "url": "https://www.ben-evans.com/benedictevans/2024/6/8/building-ai-products",
        "title": "Building AI products",
        "author": "Benedict Evans",
        "publisher": "Benedict Evans",
        "category": "vc",
        "published_at": "2024-06",
    },
    # ---------------- Bessemer ----------------
    "bessemer-state-of-ai-2025": {
        "url": "https://www.bvp.com/atlas/the-state-of-ai-2025",
        "title": "The State of AI 2025",
        "author": "Bessemer Venture Partners",
        "publisher": "Bessemer Venture Partners",
        "category": "vc",
        "published_at": "2025-08",
    },
    # ---------------- Asianometry / Jon Y ----------------
    "asianometry-600b-ai-chip-giant-2024": {
        "url": "https://www.asianometry.com/p/the-600-billion-ai-chip-giant",
        "title": "The $600 Billion AI Chip Giant",
        "author": "Jon Y",
        "publisher": "Asianometry",
        "category": "vc",
        "published_at": "2024-08",
    },
    "asianometry-ais-hardware-problem-2023": {
        "url": "https://www.asianometry.com/p/ais-hardware-problem",
        "title": "AI's Hardware Problem",
        "author": "Jon Y",
        "publisher": "Asianometry",
        "category": "vc",
        "published_at": "2023-04",
    },
    "asianometry-is-the-ai-boom-real-2024": {
        "url": "https://www.asianometry.com/p/is-the-ai-boom-real",
        "title": "Is the AI Boom Real?",
        "author": "Jon Y",
        "publisher": "Asianometry",
        "category": "vc",
        "published_at": "2024-03",
    },
    "asianometry-nvidia-history-culture-2024": {
        "url": "https://www.asianometry.com/p/nvidias-unique-history-and-culture",
        "title": "Nvidia's Unique History and Culture",
        "author": "Jon Y",
        "publisher": "Asianometry",
        "category": "vc",
        "published_at": "2024-12",
    },
    # ---------------- Lecturer external_links ----------------
    "lecturer-6-startup-stages": {
        "url": "https://6startupstages.com/",
        "title": "The Six Startup Stages",
        "author": None,
        "publisher": "6startupstages.com",
        "category": "lecturer_reading_list",
        "published_at": None,
    },
    "lecturer-fs-blog-chestertons-fence": {
        "url": "https://fs.blog/chestertons-fence/",
        "title": "Chesterton's Fence",
        "author": "Farnham Street",
        "publisher": "Farnham Street",
        "category": "lecturer_reading_list",
        "published_at": None,
    },
    "lecturer-ribbonfarm-gervais-principle": {
        "url": "https://www.ribbonfarm.com/2009/10/07/the-gervais-principle-or-the-office-according-to-the-office/",
        "title": "The Gervais Principle, Or The Office According to The Office",
        "author": "Venkatesh Rao",
        "publisher": "ribbonfarm",
        "category": "lecturer_reading_list",
        "published_at": "2009-10",
    },
    "lecturer-wheresyoured-men-who-killed-google": {
        "url": "https://www.wheresyoured.at/the-men-who-killed-google/",
        "title": "The Men Who Killed Google",
        "author": "Edward Zitron",
        "publisher": "Where's Your Ed At",
        "category": "lecturer_reading_list",
        "published_at": None,
    },
    "lecturer-prediction-machines": {
        "url": "https://www.predictionmachines.ai/",
        "title": "Prediction Machines (book site)",
        "author": "Ajay Agrawal, Joshua Gans, Avi Goldfarb",
        "publisher": "predictionmachines.ai",
        "category": "lecturer_reading_list",
        "published_at": None,
    },
    # ---------------- Stratechery ----------------
    "stratechery-ai-and-the-big-five-2023": {
        "url": "https://stratechery.com/2023/ai-and-the-big-five/",
        "title": "AI and the Big Five",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2023-02",
    },
    "stratechery-attenuating-innovation-ai-2023": {
        "url": "https://stratechery.com/2023/attenuating-innovation-ai/",
        "title": "Attenuating Innovation (AI)",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2023-02",
    },
    "stratechery-accidental-consumer-tech-company-2023": {
        "url": (
            "https://stratechery.com/2023/the-accidental-consumer-tech-company-chatgpt-meta-and-product-market-fit-aggregation-and-apis/"
        ),
        "title": (
            "The Accidental Consumer Tech Company; ChatGPT, Meta, and Product-Market Fit; Aggregation and APIs"
        ),
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2023-02",
    },
    "stratechery-nvidia-on-the-mountaintop-2023": {
        "url": "https://stratechery.com/2023/nvidia-on-the-mountaintop/",
        "title": "Nvidia On the Mountaintop",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2023-05",
    },
    "stratechery-meta-open-sources-another-ai-model-2023": {
        "url": (
            "https://stratechery.com/2023/free-meta-open-sources-another-ai-model-moats-and-open-source-apple-and-meta/"
        ),
        "title": "Meta Open Sources Another AI Model, Moats and Open Source, Apple and Meta",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2023-07",
    },
    "stratechery-aggregators-ai-risk-2024": {
        "url": "https://stratechery.com/2024/aggregators-ai-risk/",
        "title": "Aggregator's AI Risk",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2024-04",
    },
    "stratechery-nvidia-waves-and-moats-2024": {
        "url": "https://stratechery.com/2024/nvidia-waves-and-moats/",
        "title": "Nvidia Waves and Moats",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2024-08",
    },
    "stratechery-deepseek-faq-2025": {
        "url": "https://stratechery.com/2025/deepseek-faq/",
        "title": "DeepSeek FAQ",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2025-01",
    },
    "stratechery-checking-in-on-ai-and-the-big-five-2025": {
        "url": "https://stratechery.com/2025/checking-in-on-ai-and-the-big-five/",
        "title": "Checking In on AI and the Big Five",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2025-02",
    },
    "stratechery-openais-windows-play-2025": {
        "url": "https://stratechery.com/2025/openais-windows-play/",
        "title": "OpenAI's Windows Play",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2025-10",
    },
    "stratechery-google-nvidia-and-openai-2025": {
        "url": "https://stratechery.com/2025/google-nvidia-and-openai/",
        "title": "Google, Nvidia, and OpenAI",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2025-12",
    },
    "stratechery-agents-over-bubbles-2026": {
        "url": "https://stratechery.com/2026/agents-over-bubbles/",
        "title": "Agents Over Bubbles",
        "author": "Ben Thompson",
        "publisher": "Stratechery",
        "category": "stratechery",
        "published_at": "2026-03",
    },
    # ---------------- Anthropic vendor research ----------------
    # The canonical agentic-patterns primer; cited everywhere. Anthropic's
    # /research blog is server-rendered.
    "anthropic-building-effective-agents-2024": {
        "url": "https://www.anthropic.com/research/building-effective-agents",
        "title": "Building Effective Agents",
        "author": "Erik Schluntz, Barry Zhang",
        "publisher": "Anthropic",
        "category": "vendor_research",
        "published_at": "2024-12",
    },
    # Anthropic Economic Index: empirical "what is Claude used for, by
    # occupation and task." Four reports + the launch announcement give
    # the time series labor-market framing for the workshop.
    "anthropic-economic-index-launch-2025-02": {
        "url": "https://www.anthropic.com/news/the-anthropic-economic-index",
        "title": "The Anthropic Economic Index",
        "author": "Anthropic Economic Research",
        "publisher": "Anthropic",
        "category": "vendor_research",
        "published_at": "2025-02",
    },
    "anthropic-economic-index-2025-09": {
        "url": "https://www.anthropic.com/research/anthropic-economic-index-september-2025-report",
        "title": "Anthropic Economic Index — September 2025 report",
        "author": "Anthropic Economic Research",
        "publisher": "Anthropic",
        "category": "vendor_research",
        "published_at": "2025-09",
    },
    "anthropic-economic-index-2026-01": {
        "url": "https://www.anthropic.com/research/anthropic-economic-index-january-2026-report",
        "title": "Anthropic Economic Index — January 2026 report",
        "author": "Anthropic Economic Research",
        "publisher": "Anthropic",
        "category": "vendor_research",
        "published_at": "2026-01",
    },
    "anthropic-economic-index-2026-03": {
        "url": "https://www.anthropic.com/research/economic-index-march-2026-report",
        "title": "Anthropic Economic Index — March 2026 report",
        "author": "Anthropic Economic Research",
        "publisher": "Anthropic",
        "category": "vendor_research",
        "published_at": "2026-03",
    },
    "anthropic-economic-index-geography": {
        "url": "https://www.anthropic.com/research/economic-index-geography",
        "title": "Anthropic Economic Index — Geographic distribution of Claude use",
        "author": "Anthropic Economic Research",
        "publisher": "Anthropic",
        "category": "vendor_research",
        "published_at": "2025-09",
    },
    # ---------------- MCP spec & docs ----------------
    # Server-rendered Mintlify pages expose a `.md` companion of every
    # page (same trick codified in vendors.py). Cite the rendered HTML
    # page via citation_url so users following the link get the human UI.
    "mcp-intro": {
        "url": "https://modelcontextprotocol.io/docs/getting-started/intro.md",
        "citation_url": "https://modelcontextprotocol.io/docs/getting-started/intro",
        "title": "Model Context Protocol — What is the Model Context Protocol?",
        "author": "MCP project",
        "publisher": "Model Context Protocol",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    "mcp-architecture": {
        "url": "https://modelcontextprotocol.io/docs/learn/architecture.md",
        "citation_url": "https://modelcontextprotocol.io/docs/learn/architecture",
        "title": "Model Context Protocol — Architecture overview",
        "author": "MCP project",
        "publisher": "Model Context Protocol",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    "mcp-server-concepts": {
        "url": "https://modelcontextprotocol.io/docs/learn/server-concepts.md",
        "citation_url": "https://modelcontextprotocol.io/docs/learn/server-concepts",
        "title": "Model Context Protocol — Understanding MCP servers",
        "author": "MCP project",
        "publisher": "Model Context Protocol",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    "mcp-client-concepts": {
        "url": "https://modelcontextprotocol.io/docs/learn/client-concepts.md",
        "citation_url": "https://modelcontextprotocol.io/docs/learn/client-concepts",
        "title": "Model Context Protocol — Understanding MCP clients",
        "author": "MCP project",
        "publisher": "Model Context Protocol",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    "mcp-design-principles": {
        "url": "https://modelcontextprotocol.io/community/design-principles.md",
        "citation_url": "https://modelcontextprotocol.io/community/design-principles",
        "title": "Model Context Protocol — Design Principles",
        "author": "MCP project",
        "publisher": "Model Context Protocol",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    "mcp-security-best-practices": {
        "url": "https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices.md",
        "citation_url": "https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices",
        "title": "Model Context Protocol — Security Best Practices",
        "author": "MCP project",
        "publisher": "Model Context Protocol",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    "mcp-clients-list": {
        "url": "https://modelcontextprotocol.io/clients.md",
        "citation_url": "https://modelcontextprotocol.io/clients",
        "title": "Model Context Protocol — Example Clients",
        "author": "MCP project",
        "publisher": "Model Context Protocol",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    # ---------------- Agent capability benchmarks ----------------
    # SWE-bench: cite via the docs site, fetch the canonical README from
    # the github raw URL (the swebench.com docs site is React-rendered).
    "swe-bench-readme": {
        "url": "https://raw.githubusercontent.com/SWE-bench/SWE-bench/main/README.md",
        "citation_url": "https://www.swebench.com/",
        "title": "SWE-bench — Can language models resolve real-world GitHub issues?",
        "author": "Princeton NLP / SWE-bench team",
        "publisher": "SWE-bench",
        "category": "benchmark",
        "published_at": "2024-01",
        "kind": "markdown",
    },
    # GAIA: HF dataset card is gated; the arxiv abstract page is
    # publicly readable HTML and contains the benchmark description.
    "gaia-arxiv-abstract": {
        "url": "https://arxiv.org/abs/2311.12983",
        "title": "GAIA: a benchmark for General AI Assistants",
        "author": "Mialon et al.",
        "publisher": "arXiv (Meta AI / HuggingFace)",
        "category": "benchmark",
        "published_at": "2023-11",
    },
    # ---------------- Enterprise GenAI case studies ----------------
    "klarna-ai-assistant-2024": {
        "url": "https://www.klarna.com/international/press/klarna-ai-assistant-handles-two-thirds-of-customer-service-chats-in-its-first-month/",
        "title": "Klarna AI assistant handles two-thirds of customer service chats in its first month",
        "author": "Klarna",
        "publisher": "Klarna",
        "category": "case_study",
        "published_at": "2024-02",
    },
    # ---------------- Agent platforms / coding agents ----------------
    "openai-agents-sdk-home": {
        "url": "https://openai.github.io/openai-agents-python/",
        "title": "OpenAI Agents SDK — Documentation home",
        "author": "OpenAI",
        "publisher": "OpenAI",
        "category": "agent_spec",
        "published_at": "2025-03",
    },
    "openai-platform-agents-guide": {
        "url": "https://platform.openai.com/docs/guides/agents.md",
        "citation_url": "https://platform.openai.com/docs/guides/agents",
        "title": "OpenAI platform — Agents SDK guide",
        "author": "OpenAI",
        "publisher": "OpenAI",
        "category": "agent_spec",
        "published_at": "2025-03",
        "kind": "markdown",
    },
    "openai-platform-function-calling": {
        "url": "https://platform.openai.com/docs/guides/function-calling.md",
        "citation_url": "https://platform.openai.com/docs/guides/function-calling",
        "title": "OpenAI platform — Function calling",
        "author": "OpenAI",
        "publisher": "OpenAI",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
    "claude-code-overview": {
        "url": "https://docs.claude.com/en/docs/claude-code/overview.md",
        "citation_url": "https://docs.claude.com/en/docs/claude-code/overview",
        "title": "Claude Code — Overview",
        "author": "Anthropic",
        "publisher": "Anthropic",
        "category": "agent_spec",
        "published_at": "2025-02",
        "kind": "markdown",
    },
    "claude-code-quickstart": {
        "url": "https://docs.claude.com/en/docs/claude-code/quickstart.md",
        "citation_url": "https://docs.claude.com/en/docs/claude-code/quickstart",
        "title": "Claude Code — Quickstart",
        "author": "Anthropic",
        "publisher": "Anthropic",
        "category": "agent_spec",
        "published_at": "2025-02",
        "kind": "markdown",
    },
    "claude-code-skills": {
        "url": "https://docs.claude.com/en/docs/claude-code/skills.md",
        "citation_url": "https://docs.claude.com/en/docs/claude-code/skills",
        "title": "Claude Code — Skills",
        "author": "Anthropic",
        "publisher": "Anthropic",
        "category": "agent_spec",
        "published_at": "2025-09",
        "kind": "markdown",
    },
    # Cursor docs are a pure SPA (docs.cursor.com returns a 14KB shell with
    # no `.md` companion). The Series C announcement post is the best
    # publicly-fetchable Cursor content — covers scale, positioning,
    # and the Fortune-500 adoption claim.
    "cursor-series-c-announcement": {
        "url": "https://cursor.com/blog/series-c",
        "title": "Cursor — Series C and Scale",
        "author": "Cursor / Anysphere",
        "publisher": "Cursor",
        "category": "case_study",
        "published_at": "2025-06",
    },
    "replit-agent-overview": {
        "url": "https://docs.replit.com/replitai/agent.md",
        "citation_url": "https://docs.replit.com/replitai/agent",
        "title": "Replit Agent — Overview",
        "author": "Replit",
        "publisher": "Replit",
        "category": "agent_spec",
        "published_at": "2024-09",
        "kind": "markdown",
    },
    "salesforce-agentforce-landing": {
        "url": "https://www.salesforce.com/agentforce/",
        "title": "Salesforce Agentforce — The AI Agent Platform",
        "author": "Salesforce",
        "publisher": "Salesforce",
        "category": "case_study",
        "published_at": "2024-09",
    },
    "stripe-agents-overview": {
        "url": "https://docs.stripe.com/agents.md",
        "citation_url": "https://docs.stripe.com/agents",
        "title": "Stripe — Add Stripe to your agentic workflows",
        "author": "Stripe",
        "publisher": "Stripe",
        "category": "agent_spec",
        "published_at": "2024-11",
        "kind": "markdown",
    },
}


def _fetch(url: str) -> bytes:
    referer = "/".join(url.split("/", 3)[:3]) + "/"
    cmd = [
        "curl",
        "-sL",
        "--compressed",
        "--max-time",
        "120",
        "--fail",
        "-A",
        BROWSER_HEADERS["User-Agent"],
    ]
    for h, v in BROWSER_HEADERS.items():
        if h in ("User-Agent", "Accept-Encoding"):
            continue
        cmd += ["-H", f"{h}: {v}"]
    cmd += ["-H", f"Referer: {referer}", url]
    res = subprocess.run(cmd, capture_output=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(
            f"curl failed (exit {res.returncode}): "
            f"{res.stderr.decode(errors='replace').strip() or '<no stderr>'}"
        )
    return res.stdout


def _write_manifest(slug: str, meta: dict, page_path: Path) -> None:
    blob = page_path.read_bytes()
    sha = hashlib.sha256(blob).hexdigest()
    license_text = (
        "Subscriber-archive (free Weekly Articles only); quote with "
        "attribution + link, do not redistribute the body text."
        if meta["category"] == "stratechery"
        else "Public web; quote with attribution + link."
    )
    manifest = {
        "corpus": "essays",
        "doc_id": slug,
        "title": meta["title"],
        "author": meta.get("author"),
        "publisher": meta["publisher"],
        "category": meta["category"],
        "source_url": meta.get("citation_url") or meta["url"],
        "fetched_at": date.today().isoformat(),
        "published_at": meta.get("published_at"),
        "kind": meta.get("kind", "html"),
        "license": license_text,
        "files": [
            {"path": page_path.name, "sha256": sha, "bytes": len(blob)},
        ],
    }
    (page_path.parent / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    args = set(sys.argv[1:])  # optional slug filter for retries
    failures: list[str] = []
    for slug, meta in ESSAYS.items():
        if args and slug not in args:
            continue
        out_dir = RAW / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        kind = meta.get("kind", "html")
        page_name = "page.md" if kind == "markdown" else "page.html"
        page_path = out_dir / page_name
        # Clean up any prior file under the other extension if `kind` flipped.
        other = out_dir / ("page.html" if page_name == "page.md" else "page.md")
        if other.exists():
            other.unlink()
        try:
            blob = _fetch(meta["url"])
        except Exception as e:
            print(f"FAIL {slug}: {e}", file=sys.stderr)
            failures.append(slug)
            continue
        sha = hashlib.sha256(blob).hexdigest()
        if page_path.exists() and hashlib.sha256(page_path.read_bytes()).hexdigest() == sha:
            print(f"unchanged  {slug}  ({len(blob):>9,} B)")
        else:
            page_path.write_bytes(blob)
            print(f"wrote      {slug}  ({len(blob):>9,} B)")
        _write_manifest(slug, meta, page_path)
    if failures:
        print(f"\n{len(failures)} failed: {' '.join(failures)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

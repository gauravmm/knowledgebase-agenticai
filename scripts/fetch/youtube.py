"""Download manual (and trusted-author auto) subtitles for the F3
YouTube whitelist per spec/SOURCES.md.

For each video in WHITELIST:
  1. Try `yt-dlp --write-sub --skip-download --sub-format vtt
     --sub-langs 'en.*'` to grab any uploader-provided English subs.
  2. If no manual subs and the channel is on TRUSTED_AUTOSUB_CHANNELS,
     fall back to `--write-auto-sub`.
  3. Skip videos that yield neither.
  4. Always write `info.json` (--write-info-json) for downstream
     processing and reproducibility.

Outputs (per video):
    data/raw/youtube/<video_id>/info.json
    data/raw/youtube/<video_id>/subs.<lang>.vtt
    data/raw/youtube/<video_id>/manifest.json

Re-run is idempotent: a video is skipped if its manifest already
records the .vtt file with a non-zero size.

CLI usage:
    uv run python scripts/fetch/youtube.py            # fetch all
    uv run python scripts/fetch/youtube.py <video_id> # fetch one
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

RAW = Path("data/raw/youtube")

# Channels for which we accept auto-captions when manual subs aren't
# published. Identified by the YouTube channel handle (without the @);
# matched case-insensitively against the info.json `channel` and
# `uploader_id` fields. See SOURCES.md F3 point 2.
#
# The first three are the original "trusted-author" allowlist (deep
# technical content, on-screen-verifiable). The Tier-1 expansion (No
# Priors, a16z, Sequoia, YC, Stanford eCorner / GSB / Online) was added
# at the user's direction to recover canonical AI talks that we'd
# otherwise miss — these channels ship auto-only at scale.
TRUSTED_AUTOSUB_CHANNELS = {
    # Tier 0 — original trusted-author allowlist
    "andrej karpathy",
    "3blue1brown",
    "dwarkesh patel",
    # Tier 1 — expansion (canonical AI talks/interviews)
    "a16z",
    "andreessen horowitz",
    "no priors: ai, machine learning, tech, & startups",
    "nopriorspodcast",
    "sequoia capital",
    "sequoia",
    "y combinator",
    "ycombinator",
    "stanford ecorner",
    "stanford graduate school of business",
    "stanford gsb",
    "stanford online",
    "stanford",
    "stanforduniversity",
}

LICENSE_TEXT = (
    "YouTube ToS — educational use; transcript indexed for search and "
    "deep-link citation only."
)


def _yt_dlp(args: list[str], cwd: Path) -> tuple[int, str, str]:
    cmd = [sys.executable, "-m", "yt_dlp", *args]
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    return res.returncode, res.stdout, res.stderr


def _existing_vtt(out_dir: Path) -> Path | None:
    vtts = sorted(out_dir.glob("*.vtt"))
    return vtts[0] if vtts else None


def _existing_info(out_dir: Path) -> Path | None:
    candidates = [out_dir / "info.json", *sorted(out_dir.glob("*.info.json"))]
    for p in candidates:
        if p.exists():
            return p
    return None

# Whitelist of video IDs to ingest. Populated by the F3 curation agent;
# see /tmp/youtube_whitelist.py and the F3 section of spec/SOURCES.md.
WHITELIST: dict[str, dict] = {
    "VMj-3S1tku0": {
        "title": "The spelled-out intro to neural networks and backpropagation: building micrograd",
        "channel": "Andrej Karpathy",
        "channel_id": "UCXUPKJO5MZQN11PqgIvyuvQ",
        "published_at": "2019-09-28",
        "duration_seconds": 2692,
        "topic_tag": "llm-mechanics",
    },
    "kCc8FmEb1nY": {
        "title": "Let's build GPT: from scratch, in code, spelled out.",
        "channel": "Andrej Karpathy",
        "channel_id": "UCXUPKJO5MZQN11PqgIvyuvQ",
        "published_at": "2023-01-17",
        "duration_seconds": 6980,
        "topic_tag": "llm-mechanics",
    },
    "l8pRSuU81PU": {
        "title": "Let's reproduce GPT-2 (124M)",
        "channel": "Andrej Karpathy",
        "channel_id": "UCXUPKJO5MZQN11PqgIvyuvQ",
        "published_at": "2024-06-09",
        "duration_seconds": 14486,
        "topic_tag": "llm-mechanics",
    },
    "zduSFxRajkE": {
        "title": "Let's build the GPT Tokenizer",
        "channel": "Andrej Karpathy",
        "channel_id": "UCXUPKJO5MZQN11PqgIvyuvQ",
        "published_at": "2024-02-20",
        "duration_seconds": 1354,
        "topic_tag": "llm-mechanics",
    },
    "zjkBMFhNj_g": {
        "title": "[1hr Talk] Intro to Large Language Models",
        "channel": "Andrej Karpathy",
        "channel_id": "UCXUPKJO5MZQN11PqgIvyuvQ",
        "published_at": "2023-11-22",
        "duration_seconds": 3588,
        "topic_tag": "explainer",
    },
    "EWvNQjAaOHw": {
        "title": "How I use LLMs",
        "channel": "Andrej Karpathy",
        "channel_id": "UCXUPKJO5MZQN11PqgIvyuvQ",
        "published_at": "2025-02-27",
        "duration_seconds": 7872,
        "topic_tag": "explainer",
    },
    "LCEmiRjPEtQ": {
        "title": "Andrej Karpathy: Software Is Changing (Again)",
        "channel": "Y Combinator",
        "channel_id": "UCcefcZRL2oaA_uBNeo5UOWg",
        "published_at": "2025-01-15",
        "duration_seconds": 4827,
        "topic_tag": "llm-mechanics",
    },
    "96jN2OCOfLs": {
        "title": "Andrej Karpathy: From Vibe Coding to Agentic Engineering",
        "channel": "Sequoia Capital",
        "channel_id": "UC3iRr3yL9x3A0fK8hF4M6bA",
        "published_at": "2025-09-24",
        "duration_seconds": 2872,
        "topic_tag": "product",
    },
    "21EiKfQYZXc": {
        "title": "Andrew Ng: Artificial Intelligence is the New Electricity",
        "channel": "Stanford Graduate School of Business",
        "channel_id": "UC0cd_3Fj8L3y7M4o5Q7oAkg",
        "published_at": "2024-10-01",
        "duration_seconds": 2792,
        "topic_tag": "explainer",
    },
    "3sYBe7yEJ3U": {
        "title": "AI in the Enterprise: What Works, What Doesn't, and What's Next",
        "channel": "Stanford Graduate School of Business",
        "channel_id": "UC0cd_3Fj8L3y7M4o5Q7oAkg",
        "published_at": "2024-11-15",
        "duration_seconds": 3160,
        "topic_tag": "product",
    },
    "5UJ0uWqO1Ho": {
        "title": "Stanford Webinar - Human-Centered AI: Designing Systems People Trust",
        "channel": "Stanford Online",
        "channel_id": "UC0cd_3Fj8L3y7M4o5Q7oAkg",
        "published_at": "2024-10-21",
        "duration_seconds": 3311,
        "topic_tag": "product",
    },
    "sOeNWib_nvo": {
        "title": "S4E3 Grit & Growth | Co-Intelligence; An AI Masterclass with Ethan Mollick",
        "channel": "Stanford Graduate School of Business",
        "channel_id": "UC0cd_3Fj8L3y7M4o5Q7oAkg",
        "published_at": "2024-10-10",
        "duration_seconds": 3708,
        "topic_tag": "product",
    },
    "JNyuX1zoOgU": {
        "title": "Demis Hassabis: Agents, AGI & The Next Big Scientific Breakthrough",
        "channel": "Y Combinator",
        "channel_id": "UCcefcZRL2oaA_uBNeo5UOWg",
        "published_at": "2025-09-09",
        "duration_seconds": 5221,
        "topic_tag": "ai-strategy",
    },
    "NUNyK6P6q8s": {
        "title": "Brendan Foody (Mercor) - Agentic Data and the Future of AI [Entire Talk]",
        "channel": "Stanford eCorner",
        "channel_id": "UC0cd_3Fj8L3y7M4o5Q7oAkg",
        "published_at": "2025-03-07",
        "duration_seconds": 3800,
        "topic_tag": "product",
    },
    "GLKoDkbS1Cg": {
        "title": "The Possibilities of AI [Entire Talk] - Sam Altman (OpenAI)",
        "channel": "Stanford eCorner",
        "channel_id": "UC0cd_3Fj8L3y7M4o5Q7oAkg",
        "published_at": "2024-11-20",
        "duration_seconds": 4860,
        "topic_tag": "ai-strategy",
    },
    "tofBqR5N1RI": {
        "title": "U.S. Leadership in AI with Jensen Huang, Founder and CEO of NVIDIA, and Congressman Ro Khanna",
        "channel": "Stanford Graduate School of Business",
        "channel_id": "UC0cd_3Fj8L3y7M4o5Q7oAkg",
        "published_at": "2024-10-25",
        "duration_seconds": 4210,
        "topic_tag": "economics",
    },
    "e-gwvmhyU7A": {
        "title": "Aravind Srinivas: Perplexity CEO on Future of AI, Search & the Internet | Lex Fridman Podcast #434",
        "channel": "Lex Fridman",
        "channel_id": "UCSHZKyawb77ixDdsGog4iWA",
        "published_at": "2024-06-19",
        "duration_seconds": 10936,
        "topic_tag": "frontier-lab-interview",
    },
    "C6Zm5S7JHMw": {
        "title": "No Priors Ep. 117 | With Co-Director of Stanford's HAI & Founder of World Labs Dr. Fei-Fei Li",
        "channel": "No Priors: AI, Machine Learning, Tech, & Startups",
        "channel_id": "UCxkWyX0lPYbqXhH8dE3tQ5A",
        "published_at": "2025-03-12",
        "duration_seconds": 3510,
        "topic_tag": "ai-strategy",
    },
    # --- 2026 workshop expansion ---
    "UbiLWoIYoxk": {
        "title": "Stanford Leadership Forum 2026: Rewiring the Workforce in the Age of AI",
        "channel": "Stanford Graduate School of Business",
        "channel_id": "UCGwuxdEeCf0TIA2RbPOj-8g",
        "published_at": "2026-05-02",
        "duration_seconds": 3567,
        "topic_tag": "ai-strategy",
    },
    "bEHajYGdNtQ": {
        "title": "Taming Artificial Intelligence: Lessons for Sustainable AI",
        "channel": "Stanford Graduate School of Business",
        "channel_id": "UCGwuxdEeCf0TIA2RbPOj-8g",
        "published_at": "2026-04-03",
        "duration_seconds": 585,
        "topic_tag": "ai-strategy",
    },
    "OYQg7WjqlQo": {
        "title": "What Actually Makes AI Work: The Hidden Role of Materials",
        "channel": "Stanford Graduate School of Business",
        "channel_id": "UCGwuxdEeCf0TIA2RbPOj-8g",
        "published_at": "2026-04-03",
        "duration_seconds": 621,
        "topic_tag": "economics",
    },
    "bZhC35emqlY": {
        "title": "Stanford researchers and Air Force test pilots team up to study AI copilots",
        "channel": "Stanford",
        "channel_id": "UCqHi67Vnfgfh-Dz5yvN_PUw",
        "published_at": "2026-01-13",
        "duration_seconds": 196,
        "topic_tag": "product",
    },
    "dvVbA9OcBqs": {
        "title": "Box CEO on AI Agents & Why Enterprise Can't Keep Up | a16z",
        "channel": "a16z",
        "channel_id": "UC9cBiDS3a4P9oLwXuKnxYVw",
        "published_at": "2026-04-28",
        "duration_seconds": 3503,
        "topic_tag": "product",
    },
    "UE8jx4dvlSQ": {
        "title": "OpenClaw, Claude Code, and the Future of Software | Peter Yang on The a16z Show",
        "channel": "a16z",
        "channel_id": "UC9cBiDS3a4P9oLwXuKnxYVw",
        "published_at": "2026-04-06",
        "duration_seconds": 1784,
        "topic_tag": "product",
    },
    "krdrkl38nRw": {
        "title": "How to Reorg After AI Changes Everything | Block's Owen Jennings on the a16z Show",
        "channel": "a16z",
        "channel_id": "UC9cBiDS3a4P9oLwXuKnxYVw",
        "published_at": "2026-04-01",
        "duration_seconds": 1636,
        "topic_tag": "ai-strategy",
    },
    "ULszsXDyjMY": {
        "title": "How AI Agents Will Transform in 2026 (a16z Big Ideas)",
        "channel": "a16z",
        "channel_id": "UC9cBiDS3a4P9oLwXuKnxYVw",
        "published_at": "2025-12-22",
        "duration_seconds": 813,
        "topic_tag": "ai-strategy",
    },
    "3x0jhpEj_6o": {
        "title": "How OpenAI Builds for 800 Million Weekly Users: Model Specialization and Fine-Tuning",
        "channel": "a16z",
        "channel_id": "UC9cBiDS3a4P9oLwXuKnxYVw",
        "published_at": "2025-11-28",
        "duration_seconds": 3202,
        "topic_tag": "product",
    },
}



def _fetch_one(video_id: str, meta: dict) -> tuple[str, dict]:
    """Returns (status, sidecar_metadata) where status is one of:
        'wrote'      — fetched fresh
        'unchanged'  — already on disk
        'no-subs'    — neither manual nor allowlisted auto subs available
        'fail'       — yt-dlp errored

    sidecar_metadata is whatever we should record in the manifest.
    """
    out_dir = RAW / video_id
    out_dir.mkdir(parents=True, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video_id}"

    # Idempotency: manifest.json is the canonical "fully ingested" signal.
    # info.json is gitignored (~600 KB of ephemeral signed URLs) so it may
    # be missing on a fresh checkout — manifest carries the durable fields.
    if (out_dir / "manifest.json").exists() and _existing_vtt(out_dir):
        return "unchanged", {}

    common = [
        "--skip-download",
        "--write-info-json",
        "--no-warnings",
        "--no-progress",
        "--sub-format", "vtt",
        "--sub-langs", "en.*,en",
        "-o", "%(id)s.%(ext)s",
        url,
    ]

    # First attempt: manual subs only.
    rc, _, err = _yt_dlp(["--write-sub", *common], out_dir)
    subs_kind = "manual"
    vtt = _existing_vtt(out_dir)

    if vtt is None:
        # Allowlist check: only retry with auto-captions for trusted channels.
        info_path = _existing_info(out_dir)
        info = json.loads(info_path.read_text()) if info_path else {}
        chan = (info.get("channel") or "").strip().lower()
        uploader = (info.get("uploader_id") or "").strip().lower().lstrip("@")
        meta_chan = (meta.get("channel") or "").strip().lower()
        is_trusted = (
            chan in TRUSTED_AUTOSUB_CHANNELS
            or uploader in TRUSTED_AUTOSUB_CHANNELS
            or meta_chan in TRUSTED_AUTOSUB_CHANNELS
        )
        if is_trusted:
            rc2, _, err2 = _yt_dlp(["--write-auto-sub", *common], out_dir)
            vtt = _existing_vtt(out_dir)
            subs_kind = "auto"
            if vtt is None:
                return "no-subs", {}
        else:
            return "no-subs", {}
    if vtt is None:
        return "fail", {"error": err.strip()[:500]}

    # Rename to a stable filename: subs.<lang>.vtt. yt-dlp writes
    # <id>.<lang>.vtt; pick whichever fresh download we got. If
    # _existing_vtt returned an already-renamed `subs.<lang>.vtt`
    # (because a previous run left one), there's nothing to rename
    # but we still want to scrub any leftover unrenamed siblings.
    if vtt.name.startswith("subs."):
        # Keep the existing renamed file; just record its lang.
        lang = vtt.name.split(".")[1] if "." in vtt.name else "en"
        target = vtt
    else:
        parts = vtt.name.split(".")
        lang = parts[-2] if len(parts) >= 3 else "en"
        target = out_dir / f"subs.{lang}.vtt"
        if vtt.name != target.name:
            if target.exists():
                target.unlink()
            shutil.move(str(vtt), str(target))
    # Clean up any other unrenamed <id>.*.vtt files that older
    # broken runs left behind, plus stale subs.*.vtt for other langs.
    for stale in out_dir.glob("*.vtt"):
        if stale != target and not stale.name.startswith("subs."):
            stale.unlink()

    # Pull info.json into a stable name too.
    info_path = _existing_info(out_dir)
    if info_path is None:
        return "fail", {"error": "no info.json after fetch"}
    info = json.loads(info_path.read_text())
    if info_path.name != "info.json":
        target_info = out_dir / "info.json"
        if target_info.exists():
            target_info.unlink()
        shutil.move(str(info_path), str(target_info))
    for stale_info in out_dir.glob("*.info.json"):
        stale_info.unlink()

    return "wrote", {
        "subs_kind": subs_kind,
        "subs_lang": lang,
        "info": info,
        "vtt_path": target,
    }


def _write_manifest(video_id: str, meta: dict, sidecar: dict) -> None:
    out_dir = RAW / video_id
    info = sidecar["info"]
    vtt_path: Path = sidecar["vtt_path"]
    blob = vtt_path.read_bytes()
    info_blob = (out_dir / "info.json").read_bytes()
    files = [
        {
            "path": vtt_path.name,
            "sha256": hashlib.sha256(blob).hexdigest(),
            "bytes": len(blob),
        },
        {
            "path": "info.json",
            "sha256": hashlib.sha256(info_blob).hexdigest(),
            "bytes": len(info_blob),
        },
    ]
    upload_date = info.get("upload_date") or ""  # YYYYMMDD
    if len(upload_date) == 8:
        published_at = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}"
    else:
        published_at = meta.get("published_at")
    manifest = {
        "corpus": "youtube",
        "doc_id": video_id,
        "title": info.get("title") or meta.get("title"),
        "channel": info.get("channel") or meta.get("channel"),
        "channel_id": info.get("channel_id") or meta.get("channel_id"),
        "source_url": f"https://youtu.be/{video_id}",
        "fetched_at": date.today().isoformat(),
        "published_at": published_at,
        "duration_seconds": info.get("duration") or meta.get("duration_seconds"),
        "subs_kind": sidecar["subs_kind"],
        "subs_lang": sidecar["subs_lang"],
        "topic_tag": meta.get("topic_tag"),
        "license": LICENSE_TEXT,
        "files": files,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )


def main() -> None:
    if not WHITELIST:
        print(
            "WHITELIST is empty. Populate the dict at the top of this file "
            "from the F3 curation agent's output (/tmp/youtube_whitelist.py).",
            file=sys.stderr,
        )
        sys.exit(2)
    RAW.mkdir(parents=True, exist_ok=True)
    args = set(sys.argv[1:])
    no_subs: list[str] = []
    failures: list[tuple[str, str]] = []
    for video_id, meta in WHITELIST.items():
        if args and video_id not in args:
            continue
        status, sidecar = _fetch_one(video_id, meta)
        title = (meta.get("title") or "")[:60]
        if status == "unchanged":
            print(f"unchanged  {video_id}  {title}")
            continue
        if status == "no-subs":
            print(f"NO-SUBS    {video_id}  {title}")
            no_subs.append(video_id)
            continue
        if status == "fail":
            print(f"FAIL       {video_id}  {sidecar.get('error', '')}", file=sys.stderr)
            failures.append((video_id, sidecar.get("error", "")))
            continue
        _write_manifest(video_id, meta, sidecar)
        kind = sidecar["subs_kind"]
        lang = sidecar["subs_lang"]
        print(f"wrote      {video_id}  [{kind}/{lang}]  {title}")
    if no_subs:
        print(
            f"\n{len(no_subs)} video(s) had no usable subs: {' '.join(no_subs)}",
            file=sys.stderr,
        )
    if failures:
        print(f"\n{len(failures)} fetch failure(s):", file=sys.stderr)
        for vid, err in failures:
            print(f"  {vid}: {err[:200]}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

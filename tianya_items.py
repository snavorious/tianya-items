#!/usr/bin/env python3
"""tianya_items.py - the seeder half of a two-stage ArchiveTeam project.

`tianya-grab`'s `pipeline.py` is stage two: it consumes `thread:<id>`/
`board:<id>` items a tracker hands it. This is stage one.

Discovery vector: tianya.net (2026 relaunch of 天涯社区) exposes exactly
three real API endpoints (confirmed live by reading the site's own JS
bundles directly, then confirming against the live API -- see
`tianya-grab`'s `tianyacore.py` module docstring for the full trace):
`/api/index_main`, `/api/bbs_list`, `/api/bbs_post`. Of these, only
`index_main` currently returns real, non-empty discovery data --
`bbs_list` (per-board thread listing) returns a well-formed, zero-error
EMPTY result for every one of the 15 known real board ids, across every
board checked (confirmed live, 2026-12-02): board-level browsing is
simply not populated yet in this still-early-stage restoration, not a
bug in this tool. There is also no search endpoint (confirmed: no working
guesses, and a direct read of the site's own JS found no third
`fetch(...)` call site beyond the three listed above), and the thread-id
space is sparse, not worth sweeping sequentially (confirmed: evenly-
spaced id guesses from 1 to 10,000,000 all returned clean, real 404s).

This means `index_main`'s own curated highlight lists (mostVisited,
annualHot, recentReply, readingHot, newPublish) are, today, the ONLY real
discovery mechanism -- confirmed live to yield exactly 41 distinct real
thread ids as of 2026-12-02, including the opening thread of 《明朝那些事
儿》("Ming Dynasty Chronicles"), one of the most famous works ever
serialized on the original site, confirmed restored with its full
376-reply, 8-page thread intact.

WHAT THIS IS NOT: anything resembling a complete inventory of tianya.net,
even a lower-bound sample of it the way this warrior family's other
seeders are. 41 threads is the entire real, live, currently-known corpus,
not a sample of a much larger one -- the site's own new operators
describe this as a gradual, in-progress restoration ("分步骤逐步恢复"),
so this number is expected to grow over time as more of the original
~127-million-user site's historical data gets migrated back. Re-running
this tool periodically (its `--state` file tracks what's already been
seeded) is the intended usage pattern, and `bbs_list` is checked again on
every run specifically so this seeder picks up real board-level listings
automatically the moment they become populated, with no code change
needed.

Item names are emitted in the format `grab/pipeline.py`'s `ResolveItem`
accepts:

    thread:<id>
    board:<id>

Examples:
  python3 tianya_items.py --survey
  python3 tianya_items.py --out items.txt --state state.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
BASE = "https://www.tianya.net"

# The real board ids this tool could find, read directly out of the
# site's own router JS bundle (a hardcoded menu, not an API response) --
# confirmed live, 2026-12-02. See tianya-grab's tianyacore.py for the same
# list and the "always returns empty today" finding.
BOARD_IDS = [1100, 1101, 1102, 1103, 1104, 1105, 1106, 1107, 1108, 1109,
            1110, 1301, 1401, 1501, 1601]

HIGHLIGHT_KEYS = ["mostVisited", "annualHot", "recentReply", "readingHot",
                 "newPublish"]


def fetch(url, retries=4, timeout=30, backoff=3.0, log=print):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                        "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as exc:                      # noqa: BLE001
            last = exc
            log("retrying %s after %s" % (url, exc))
            if attempt + 1 < retries:
                time.sleep(backoff * (attempt + 1))
    raise RuntimeError("fetch failed for %s: %s" % (url, last))


def fetch_index_main_thread_ids(log=print):
    """Every distinct thread id in the homepage's own curated highlight
    lists -- today's only real discovery source (see module docstring)."""
    text = fetch("%s/api/index_main" % BASE, log=log)
    try:
        data = json.loads(text)
    except ValueError:
        log("index_main response was not valid JSON")
        return []
    if data.get("status") != "success":
        return []
    ids = []
    seen = set()
    for key in HIGHLIGHT_KEYS:
        for item in (data.get("data", {}).get(key) or []):
            tid = item.get("id")
            if tid is not None and tid not in seen:
                seen.add(tid)
                ids.append(tid)
    return ids


def fetch_board_thread_ids(board_id, max_pages=50, log=print):
    """Every thread id a board's listing reports, across all its pages --
    confirmed live to currently be empty for every known board, but
    checked on every run so this seeder starts yielding real ids the
    moment this becomes populated, with no code change needed."""
    ids = []
    page = 1
    while page <= max_pages:
        text = fetch("%s/api/bbs_list?boardId=%s&tab=&page=%d"
                     % (BASE, board_id, page), log=log)
        try:
            data = json.loads(text)
        except ValueError:
            break
        if data.get("status") != "success":
            break
        posts = data.get("posts") or []
        if not posts:
            break
        ids.extend(p.get("id") for p in posts if p.get("id"))
        total_pages = (data.get("pagination") or {}).get("totalPages") or 1
        if page >= total_pages:
            break
        page += 1
    return ids


def load_state(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return {"seeded_thread_ids": [], "seeded_board_ids": []}


def save_state(path, state):
    if not path:
        return
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="append thread:<id>/board:<id> lines here")
    ap.add_argument("--state", help="JSON file tracking ids already "
                    "seeded, so a re-run only emits what's new")
    ap.add_argument("--no-boards", action="store_true",
                    help="skip the (currently always-empty) board-listing "
                    "check, for a faster run")
    ap.add_argument("--survey", action="store_true",
                    help="report the current count found, write nothing")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    log = (lambda *a: None) if args.quiet else (lambda m: print(m, file=sys.stderr))

    thread_ids = fetch_index_main_thread_ids(log=log)
    board_thread_ids = []
    if not args.no_boards:
        for bid in BOARD_IDS:
            board_thread_ids.extend(fetch_board_thread_ids(bid, log=log))

    all_thread_ids = []
    seen = set()
    for tid in thread_ids + board_thread_ids:
        if tid not in seen:
            seen.add(tid)
            all_thread_ids.append(tid)

    if args.survey:
        print("tianya: %d distinct thread id(s) found (%d via index_main, "
              "%d via board listings) -- this IS the entire real, "
              "currently-known corpus, not a sample; tianya.net's own "
              "restoration is explicitly gradual and in-progress, so this "
              "is expected to grow with re-runs over time, not a "
              "complete inventory of the historical site"
              % (len(all_thread_ids), len(thread_ids), len(board_thread_ids)))
        return 0

    state = load_state(args.state)
    already = set(state.get("seeded_thread_ids") or [])
    new_ids = [tid for tid in all_thread_ids if tid not in already]

    if not new_ids:
        log("nothing new to seed")
        save_state(args.state, state)
        return 0

    if args.out:
        with open(args.out, "a", encoding="utf-8") as fh:
            for tid in new_ids:
                fh.write("thread:%s\n" % tid)
    else:
        for tid in new_ids:
            print("thread:%s" % tid)

    state["seeded_thread_ids"] = sorted(already | set(new_ids))
    save_state(args.state, state)
    log("seeded %d new thread id(s)" % len(new_ids))
    return 0


if __name__ == "__main__":
    sys.exit(main())

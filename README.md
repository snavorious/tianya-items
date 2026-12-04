# tianya-items

The seeder half of a two-stage ArchiveTeam-style project for
[tianya.net](https://www.tianya.net/). [`tianya-grab`](https://github.com/snavorious/tianya-grab)'s
`pipeline.py` is stage two: it consumes `thread:<id>`/`board:<id>` items
a tracker hands it. This is stage one.

## Discovery vector

tianya.net (the 2026 relaunch of 天涯社区/Tianya Club) exposes exactly
three real API endpoints (confirmed live by reading the site's own JS
bundles directly -- see `tianya-grab`'s `tianyacore.py` module docstring
for the full trace): `/api/index_main`, `/api/bbs_list`, `/api/bbs_post`.
Of these, only `index_main` currently returns real, non-empty discovery
data -- `bbs_list` (per-board thread listing) returns a well-formed,
zero-error **empty** result for every one of the 15 known real board ids,
checked across every one (confirmed live, 2026-12-02): board-level
browsing is simply not populated yet in this still-early-stage
restoration, not a bug in this tool. There is also no search endpoint
(confirmed: no working guesses, and a direct read of the site's own JS
found no third `fetch(...)` call site beyond the three listed above), and
the thread-id space is sparse, not worth sweeping sequentially (confirmed:
evenly-spaced id guesses from 1 to 10,000,000 all returned clean, real
404s).

This means `index_main`'s own curated highlight lists (mostVisited,
annualHot, recentReply, readingHot, newPublish) are, today, the **only**
real discovery mechanism -- confirmed live to yield exactly **41 distinct
real thread ids** as of 2026-12-02, including the opening thread of
《明朝那些事儿》("Ming Dynasty Chronicles"), one of the most famous works
ever serialized on the original site, confirmed restored with its full
376-reply, 8-page thread completely intact.

```
python3 tianya_items.py --survey
python3 tianya_items.py --out items.txt --state state.json
python3 tianya_items.py --out items.txt --state state.json --no-boards
```

`--state` tracks which thread ids have already been seeded, so a re-run
against unchanged data emits nothing new. `--no-boards` skips the
(currently always-empty, but still real and cheap) board-listing check
for a faster run.

**What this is not: anything resembling a complete inventory of
tianya.net**, even a lower-bound *sample* of a much larger corpus the way
this warrior family's other seeders are. 41 threads **is** the entire
real, live, currently-known corpus today, full stop -- not a sample of
it. The site's own new operators describe this as a gradual, in-progress
restoration, so this number is expected to grow substantially over time
as more of the original ~127-million-user site's historical data gets
migrated back. Re-running this tool periodically is the intended usage
pattern, not a one-time walk -- and `bbs_list` is checked again on every
run specifically so this seeder starts picking up real board-level
listings automatically the moment they become populated, with no code
change needed.

**What this is not, second item**: a guarantee every seeded thread stays
reachable -- content could be removed again during the restoration's own
ongoing work. The grab pipeline discovers and records that outcome, not
a failure of this seeder.

## Tests

```
python3 tests/test_items.py
```

Fully offline -- mocks every HTTP call.

## License

MIT.

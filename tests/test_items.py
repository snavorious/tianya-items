#!/usr/bin/env python3
"""Unit tests for tianya_items.py (no network needed)."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
import tianya_items as TI


def _fake_index_main(ids_by_key):
    data = {k: [] for k in TI.HIGHLIGHT_KEYS}
    data.update(ids_by_key)
    for k in data:
        data[k] = [{"id": i, "title": "t", "author": "a", "boardId": 1100,
                   "boardName": "x", "boardAlias": "y"} for i in data[k]]
    return json.dumps({"status": "success", "data": data})


def _fake_board_list(posts_by_page):
    def handler(page):
        posts = posts_by_page.get(page, [])
        return json.dumps({
            "status": "success", "boardId": "1100", "boardName": "x",
            "boardAlias": "y",
            "posts": [{"id": i} for i in posts],
            "pagination": {"totalCount": sum(len(v) for v in posts_by_page.values()),
                          "pageSize": 25, "currentPage": page,
                          "totalPages": max(posts_by_page) if posts_by_page else 1},
        })
    return handler


def test_fetch_index_main_thread_ids_dedupes_across_lists():
    real = TI.fetch
    TI.fetch = lambda url, **kw: _fake_index_main({
        "mostVisited": [1, 2], "annualHot": [2, 3]})
    try:
        ids = TI.fetch_index_main_thread_ids(log=lambda *_: None)
    finally:
        TI.fetch = real
    assert ids == [1, 2, 3]
    print("test_items: fetch_index_main_thread_ids dedupes a thread "
          "appearing in more than one highlight list")


def test_fetch_board_thread_ids_paginates():
    handler = _fake_board_list({1: [10, 11], 2: [12]})
    real = TI.fetch
    TI.fetch = lambda url, **kw: handler(1 if "page=1" in url else 2)
    try:
        ids = TI.fetch_board_thread_ids(1100, log=lambda *_: None)
    finally:
        TI.fetch = real
    assert ids == [10, 11, 12]
    print("test_items: fetch_board_thread_ids pages through a board "
          "listing until no more posts are reported")


def test_fetch_board_thread_ids_handles_the_real_currently_empty_case():
    real = TI.fetch
    TI.fetch = lambda url, **kw: json.dumps({
        "status": "success", "boardId": "1101", "boardName": "x",
        "posts": [], "pagination": {"totalCount": 0, "totalPages": 1}})
    try:
        ids = TI.fetch_board_thread_ids(1101, log=lambda *_: None)
    finally:
        TI.fetch = real
    assert ids == []
    print("test_items: fetch_board_thread_ids returns cleanly empty for "
          "the real, currently-empty board-listing shape, not an error")


def test_main_seeds_from_index_main_and_boards_combined():
    real_fetch = TI.fetch
    real_boards = TI.BOARD_IDS

    def fake_fetch(url, **kw):
        if "index_main" in url:
            return _fake_index_main({"mostVisited": [1]})
        if "boardId=1100" in url:
            return json.dumps({
                "status": "success", "boardId": "1100", "boardName": "x",
                "posts": [{"id": 2}],
                "pagination": {"totalCount": 1, "totalPages": 1}})
        return json.dumps({
            "status": "success", "boardId": "other", "boardName": "y",
            "posts": [], "pagination": {"totalCount": 0, "totalPages": 1}})

    TI.fetch = fake_fetch
    TI.BOARD_IDS = [1100, 1101]
    tmp = tempfile.mkdtemp()
    out_path = os.path.join(tmp, "items.txt")
    state_path = os.path.join(tmp, "state.json")
    try:
        rc = TI.main(["--out", out_path, "--state", state_path, "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["thread:1", "thread:2"]

        # A second run against the same (unchanged) data must emit nothing.
        rc = TI.main(["--out", out_path, "--state", state_path, "--quiet"])
        assert rc == 0
        with open(out_path) as fh:
            lines = fh.read().splitlines()
        assert lines == ["thread:1", "thread:2"]   # unchanged
    finally:
        TI.fetch = real_fetch
        TI.BOARD_IDS = real_boards
    print("test_items: main() seeds threads found via both index_main and "
          "board listings, deduped, and a re-run against unchanged data "
          "seeds nothing new via --state")


def test_main_no_boards_flag_skips_board_check():
    calls = []

    def fake_fetch(url, **kw):
        calls.append(url)
        if "index_main" in url:
            return _fake_index_main({"mostVisited": [1]})
        raise AssertionError("board listing must not be fetched: %s" % url)

    real = TI.fetch
    TI.fetch = fake_fetch
    tmp = tempfile.mkdtemp()
    out_path = os.path.join(tmp, "items.txt")
    try:
        rc = TI.main(["--out", out_path, "--no-boards", "--quiet"])
        assert rc == 0
        assert all("bbs_list" not in c for c in calls)
    finally:
        TI.fetch = real
    print("test_items: --no-boards skips the board-listing check entirely")


def main():
    test_fetch_index_main_thread_ids_dedupes_across_lists()
    test_fetch_board_thread_ids_paginates()
    test_fetch_board_thread_ids_handles_the_real_currently_empty_case()
    test_main_seeds_from_index_main_and_boards_combined()
    test_main_no_boards_flag_skips_board_check()
    print("test_items: all passed")


if __name__ == "__main__":
    main()

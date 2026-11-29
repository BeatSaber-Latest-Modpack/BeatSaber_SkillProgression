"""BeatSaver key (bsr) and first upload time of every model song, for the map hover and the upload date filter (D-070).

BeatSaver: GET /maps/hash/{h1,...,h50} (50 hashes per request), `id` = key, `uploaded` = first upload (not the latest
version; BeatLeader's song `uploadTime` matched it within 2 days on 49 of 50 sampled maps, the 50th had none).
Songs BeatSaver doesn't return (deleted maps) fall back to the BeatLeader song objects cached by fetch_pool_ratings.py
and fetch_curated.py (`id` minus BeatLeader's trailing "x" suffix, `uploadTime`). Unknown time = 0.
Cached in data/explore/17_songs/songs.json ({HASH: {"Key", "UploadTime"}}); only songs not cached yet are fetched
(~3 min first run). build_model.py reads the cache; update_model.py calls song_info() for its maps.
Run from training/:  .venv/Scripts/python fetch_song_info.py   (after fetch_pool_ratings.py and fetch_curated.py)
"""
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

from fetch_pool_ratings import USER_AGENT

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "explore"))
from common import connect, out_dir  # noqa: E402

BEATSAVER = "https://api.beatsaver.com/maps/hash/{}"
BATCH = 50
MODEL = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "model", "model.json.gz"))


def cache_path():
    return os.path.join(out_dir("17_songs"), "songs.json")


def load_cache():
    path = cache_path()
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


def beatsaver(hashes):
    """{HASH: {"Key", "UploadTime"}} of the hashes BeatSaver knows."""
    out = {}
    for i in range(0, len(hashes), BATCH):
        batch = [h.lower() for h in hashes[i:i + BATCH]]
        req = urllib.request.Request(BEATSAVER.format(",".join(batch)), headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                docs = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            docs = {}
        if len(batch) == 1 and "id" in docs:  # one hash: the map itself, not a dict by hash
            docs = {batch[0]: docs}
        for h, m in docs.items():
            if m and m.get("id"):
                up = m.get("uploaded") or m.get("createdAt") or ""
                try:
                    t = int(datetime.fromisoformat(up.replace("Z", "+00:00")).timestamp())
                except ValueError:
                    t = 0
                out[h.upper()] = {"Key": m["id"], "UploadTime": t}
        if (i // BATCH + 1) % 50 == 0:
            print(f"BeatSaver {i + len(batch)}/{len(hashes)}", flush=True)
        time.sleep(0.2)
    return out


def beatleader_cached():
    """{HASH: {"Key", "UploadTime"}} from the cached BeatLeader /leaderboards/hash responses."""
    out = {}
    for d in ("08_pool_ratings", "09_curated"):
        raw = out_dir(os.path.join(d, "raw"))
        for f in os.listdir(raw):
            try:
                s = json.load(open(os.path.join(raw, f), encoding="utf-8")).get("song") or {}
            except (ValueError, OSError):
                continue
            if s.get("hash") and s.get("id"):
                out[s["hash"].upper()] = {"Key": str(s["id"]).rstrip("x"), "UploadTime": int(s.get("uploadTime") or 0)}
    return out


def song_info(hashes):
    """Key and upload time of the given song hashes: cached, else BeatSaver, else cached BeatLeader data."""
    cache = load_cache()
    todo = sorted({h.upper() for h in hashes} - set(cache))
    if todo:
        print(f"song info: {len(todo)} songs to fetch", flush=True)
        found = beatsaver(todo)
        fallback = beatleader_cached() if len(found) < len(todo) else {}
        for h in todo:
            if h in found:
                cache[h] = found[h]
            elif h in fallback:
                cache[h] = fallback[h]
        json.dump(cache, open(cache_path(), "w", encoding="utf-8"))
        print(f"song info: {len(found)} from BeatSaver, {sum(1 for h in todo if h not in found and h in fallback)} "
              f"from BeatLeader, {sum(1 for h in todo if h not in cache)} unknown", flush=True)
    return cache


def model_hashes():
    """Songs a full build can contain: BeatLeader-ranked (population DB), pool ratings, curated, and the current model."""
    hashes = {h.upper() for (h,) in connect().execute("select Hash from Leaderboards where ModeName = 'Standard'")}
    for d, name in (("08_pool_ratings", "pool_ratings.json"), ("09_curated", "curated.json")):
        path = os.path.join(out_dir(d), name)
        if os.path.exists(path):
            hashes |= {m["Hash"].upper() for m in json.load(open(path, encoding="utf-8"))}
    if os.path.exists(MODEL):
        hashes |= {m["Hash"].upper() for m in json.load(gzip.open(MODEL, "rt", encoding="utf-8"))["Maps"]}
    return hashes


def main():
    hashes = model_hashes()
    info = song_info(hashes)
    known = [h for h in hashes if h in info]
    print(f"{len(hashes)} songs: {len(known)} with a key, {sum(1 for h in known if info[h]['UploadTime'] > 0)} "
          f"with an upload time -> {cache_path()}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fill mapcache/google_geocoded.csv from mapcache/geocode_queue.csv via the
Google Geocoding API, then re-run build_permits_CA.py to merge the results.

Usage:
    python geocode_google.py --key=YOUR_API_KEY            # full run
    python geocode_google.py --key=... --limit 50          # test on 50 addresses
    python geocode_google.py --dry-run                     # queue size + cost estimate
    KEY=... python geocode_google.py                       # env var also works

* resumable: results are flushed to the cache every 50 lookups (and at exit),
  so an interrupted run loses nothing; re-running skips already-cached queries.
* gentle: ~10 req/s; exponential backoff on OVER_QUERY_LIMIT / 5xx.
* queries are constrained to California via components, and disambiguated with
  the county/city name built by build_permits_CA.py.
"""
import argparse
import csv
import os
import sys
import time

import requests

CODE = os.path.dirname(os.path.abspath(__file__))   # dynamic_map/code
PIPE = os.path.dirname(CODE)                        # dynamic_map
CACHE = f"{PIPE}/output/mapcache"
QUEUE = f"{CACHE}/geocode_queue.csv"
GOOGLE = f"{CACHE}/google_geocoded.csv"
API = "https://maps.googleapis.com/maps/api/geocode/json"
RPS = 10          # requests per second
FLUSH_EVERY = 50


def norm(q):
    return " ".join(str(q).upper().split()).strip(" ,")


def load_cache_keys():
    keys = set()
    if os.path.exists(GOOGLE):
        with open(GOOGLE) as f:
            for row in csv.reader(f):
                if row and row[0] != "key":
                    keys.add(row[0])
    return keys


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--key", default=os.environ.get("KEY", os.environ.get("GOOGLE_MAPS_API_KEY", "")))
    ap.add_argument("--limit", type=int, default=0, help="geocode at most N queries (test)")
    ap.add_argument("--dry-run", action="store_true", help="only report queue size")
    args = ap.parse_args()

    if not os.path.exists(QUEUE):
        sys.exit("no geocode_queue.csv - run build_permits_CA.py first")
    with open(QUEUE) as f:
        queue = [r["query"] for r in csv.DictReader(f)]
    cached = load_cache_keys()
    todo = [q for q in queue if norm(q) not in cached]
    n_todo = len(todo)
    if args.limit:
        todo = todo[: args.limit]
    print(f"queue: {len(queue)} unique | already cached: {len(queue)-n_todo} | "
          f"to geocode now: {len(todo)} of {n_todo} pending "
          f"(est. ${len(todo)*5/1000:.2f} at $5/1k)")
    if args.dry_run or not todo:
        return
    if not args.key:
        sys.exit("no API key: pass --key=... or set KEY / GOOGLE_MAPS_API_KEY")

    sess = requests.Session()
    out = []
    n_ok = n_zero = n_err = 0
    t_last = 0.0

    def flush():
        if not out:
            return
        new = not os.path.exists(GOOGLE)
        with open(GOOGLE, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["key", "lon", "lat", "match_type", "status", "formatted"])
            w.writerows(out)
        out.clear()

    try:
        for i, q in enumerate(todo, 1):
            wait = t_last + 1.0 / RPS - time.time()
            if wait > 0:
                time.sleep(wait)
            t_last = time.time()
            for attempt in range(6):
                try:
                    r = sess.get(API, params=dict(address=q, key=args.key,
                                                  components="country:US|administrative_area:CA"),
                                 timeout=15)
                    j = r.json()
                except requests.RequestException as e:
                    sys.exit(f"network error: {e}")
                st = j.get("status", "UNKNOWN")
                if st == "OVER_QUERY_LIMIT" or r.status_code >= 500:
                    time.sleep(min(2 ** attempt * 2, 60))
                    continue
                if st == "REQUEST_DENIED":
                    sys.exit(f"REQUEST_DENIED - check the key/API enablement: "
                             f"{j.get('error_message', '')}")
                break
            res = j.get("results", [])
            if st == "OK" and res:
                loc = res[0]["geometry"]["location"]
                out.append([norm(q), str(loc["lng"]), str(loc["lat"]),
                            res[0]["geometry"].get("location_type", ""), st,
                            res[0].get("formatted_address", "")])
                n_ok += 1
            elif st == "ZERO_RESULTS":
                out.append([norm(q), "", "", "", st, ""])
                n_zero += 1
            else:
                out.append([norm(q), "", "", "", st, j.get("error_message", "")])
                n_err += 1
            if i % 25 == 0:
                print(f"  {i}/{len(todo)}  ok={n_ok} zero={n_zero} err={n_err}", flush=True)
            if len(out) >= FLUSH_EVERY:
                flush()
    finally:
        flush()
    print(f"done: ok={n_ok} zero_results={n_zero} errors={n_err} -> {GOOGLE}")
    print("now re-run: python build_permits_CA.py")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Validate the published TVBox stable.json and its bundled local resources.

Remote playback endpoints are intentionally reported as warnings only: HTTP
availability does not prove that a TVBox client can decode/play a stream.
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "stable.json"
RAW_URL = "https://raw.githubusercontent.com/runse365/tvbox/master/stable.json"


def fail(message):
    print(f"ERROR: {message}")
    return False


def load_config():
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"stable.json is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("stable.json root must be an object")
    return data


def local_refs(value, where="$"):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from local_refs(child, f"{where}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from local_refs(child, f"{where}[{index}]")
    elif isinstance(value, str) and value.startswith("./"):
        # Values with metadata suffixes (e.g. ;md5;...) refer to the first part.
        path_text = value.split(";", 1)[0]
        if not any(token in path_text for token in ("{", "}", "$")):
            yield where, path_text


def check_local_resources(data):
    ok = True
    refs = list(local_refs(data))
    for where, relative in refs:
        candidate = (ROOT / relative[2:]).resolve()
        try:
            candidate.relative_to(ROOT.resolve())
        except ValueError:
            ok = fail(f"local reference escapes repository at {where}: {relative}") and ok
            continue
        if not candidate.is_file():
            ok = fail(f"missing local resource at {where}: {relative}") and ok

    spider = data.get("spider", "")
    parts = spider.split(";") if isinstance(spider, str) else []
    if len(parts) >= 3 and parts[1].lower() == "md5":
        expected = parts[2].strip().lower()
        if not re.fullmatch(r"[0-9a-f]{32}", expected):
            ok = fail(f"invalid Spider MD5 declaration: {expected}") and ok
        else:
            spider_file = (ROOT / parts[0].removeprefix("./")).resolve()
            if spider_file.is_file():
                actual = hashlib.md5(spider_file.read_bytes()).hexdigest()
                if actual != expected:
                    ok = fail(f"Spider MD5 mismatch: expected {expected}, got {actual}") and ok
                else:
                    print(f"OK: Spider MD5 matches ({actual})")
    elif spider:
        print("WARNING: Spider has no MD5 declaration")

    print(f"Checked {len(refs)} local file references")
    return ok


def check_raw_endpoint():
    request = Request(RAW_URL, headers={"User-Agent": "TVBox-Stable-HealthCheck/1.0"})
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                body = response.read()
            parsed = json.loads(body.decode("utf-8-sig"))
            if not isinstance(parsed, dict) or not parsed.get("sites"):
                raise ValueError("remote stable.json is valid JSON but has no sites")
            print(f"OK: published raw URL returned valid config ({len(parsed['sites'])} sites)")
            return True
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
    return fail(f"published raw URL unavailable/invalid after 3 attempts: {last_error}")


def warn_remote_lives(data):
    # Do not fail the build on third-party IPTV endpoints: transient HTTP errors,
    # geo restrictions and client-specific playback rules are common.
    lives = data.get("lives", [])
    for item in lives if isinstance(lives, list) else []:
        url = item.get("url") if isinstance(item, dict) else None
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            continue
        request = Request(url, headers={"User-Agent": "TVBox-Stable-HealthCheck/1.0"})
        try:
            with urlopen(request, timeout=8) as response:
                print(f"REMOTE {response.status}: {item.get('name', 'live')} -> {url}")
        except Exception as exc:
            print(f"WARNING: remote live source unavailable (not blocking): {item.get('name', 'live')} -> {url} ({exc})")


def main():
    try:
        data = load_config()
    except Exception as exc:
        return 1 if fail(str(exc)) is False else 0

    sites = data.get("sites")
    if not isinstance(sites, list) or not sites:
        fail("sites must be a non-empty array")
        return 1

    keys = [site.get("key") for site in sites if isinstance(site, dict)]
    if len(keys) != len(sites) or any(not key for key in keys):
        fail("every site must be an object with a non-empty key")
        return 1
    duplicates = sorted({key for key in keys if keys.count(key) > 1})
    if duplicates:
        fail("duplicate site keys: " + ", ".join(duplicates))
        return 1

    print(f"OK: stable.json parsed; {len(sites)} sites, {len(data.get('lives', []))} live groups")
    local_ok = check_local_resources(data)
    raw_ok = check_raw_endpoint()
    warn_remote_lives(data)
    return 0 if local_ok and raw_ok else 1


if __name__ == "__main__":
    sys.exit(main())

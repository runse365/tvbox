#!/usr/bin/env python3
"""Centralized blocklist sync; runs after scheduled source refreshes.

Apply the repository's central TVBox ad-domain blocklist to every published root config."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = [
    "stable.json", "367.json", "0821.json", "0825.json", "0826.json",
    "0827.json", "9918.json", "99188.json", "js.json", "jsm.json",
    "dianshi.json", "fty.json",
]
REQUIRED = ["701701.com", "www.701701.com"]

def load(path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)

def save(path, data):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

def main():
    central = load(ROOT / "stable.json")
    blocked = list(dict.fromkeys([*(central.get("ads") or []), *REQUIRED]))
    changed = []
    for name in CONFIGS:
        path = ROOT / name
        if not path.exists():
            continue
        data = load(path)
        old = data.get("ads") or []
        merged = list(dict.fromkeys([*blocked, *old, *REQUIRED]))
        if merged != old:
            data["ads"] = merged
            save(path, data)
            changed.append(name)
    print("Applied", len(blocked), "central ad domains to:", ", ".join(changed))

if __name__ == "__main__":
    main()

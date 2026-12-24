#!/usr/bin/env python3
"""Reapply centralized TVBox ad domains and HLS ad-removal rules after source refreshes.
Version: 4 - include 701701 ad markers in magnet metadata filtering.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = [
    "stable.json", "367.json", "0821.json", "0825.json", "0826.json",
    "0827.json", "9918.json", "99188.json", "js.json", "jsm.json",
    "dianshi.json", "fty.json",
]
REQUIRED = ["701701.com", "www.701701.com", "ffzyad.com"]
REQUIRED_MAGNET_MARKERS = ["701701\\.com", "www\\.701701\\.com", "701701"]

def load(path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)

def save(path, data):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

def stable_ad_rules(stable):
    """Keep stream-cleaning rules; exclude proxy, sniffing and auto-click rules."""
    result = []
    for rule in stable.get("rules", []) or []:
        name = str(rule.get("name", ""))
        if any(word in name.lower() for word in ("proxy", "嗅探", "点击", "點擊")):
            continue
        result.append(rule)
    return result

def main():
    stable = load(ROOT / "stable.json")
    blocked = list(dict.fromkeys([*(stable.get("ads") or []), *REQUIRED]))
    ad_rules = stable_ad_rules(stable)
    changed = []
    for name in CONFIGS:
        path = ROOT / name
        if not path.exists():
            continue
        data = load(path)
        old_ads = data.get("ads") or []
        merged_ads = list(dict.fromkeys([*blocked, *old_ads, *REQUIRED]))
        old_rules = data.get("rules") or []
        seen = {json.dumps(rule, ensure_ascii=False, sort_keys=True) for rule in old_rules}
        merged_rules = list(old_rules)
        for rule in ad_rules:
            key = json.dumps(rule, ensure_ascii=False, sort_keys=True)
            if key not in seen:
                merged_rules.append(rule)
                seen.add(key)
        # Reapply 701701 markers to every magnet rule, including older duplicate rules.
        for rule in merged_rules:
            if "magnet" in (rule.get("hosts") or []):
                patterns = rule.setdefault("regex", [])
                for marker in REQUIRED_MAGNET_MARKERS:
                    if marker not in patterns:
                        patterns.append(marker)
        if merged_ads != old_ads or merged_rules != old_rules:
            data["ads"] = merged_ads
            data["rules"] = merged_rules
            save(path, data)
            changed.append(name)
    print(f"Applied {len(blocked)} blocked domains and {len(ad_rules)} stream ad rules to: {', '.join(changed)}")

if __name__ == "__main__":
    main()

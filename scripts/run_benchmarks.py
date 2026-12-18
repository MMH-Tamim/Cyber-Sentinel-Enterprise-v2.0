"""Small repeatable local workload benchmark for the deterministic analyzer."""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cyber_sentinel.analyzer import analyze_posts  # noqa: E402


def main() -> int:
    results = []
    for count in (100, 1_000, 5_000):
        posts = [{"id": f"P{i}", "text": f"Coffee at Alder Row at 7am. Draft sequence item {i}."} for i in range(count)]
        samples = []
        for _ in range(3):
            started = time.perf_counter()
            result = analyze_posts(posts, findings_limit=25)
            samples.append((time.perf_counter() - started) * 1000)
        results.append({
            "posts": count,
            "median_ms": round(statistics.median(samples), 2),
            "min_ms": round(min(samples), 2),
            "max_ms": round(max(samples), 2),
            "findings_total": result["total_findings_count"],
            "recommendations": result["recommendation_count"],
        })
    print(json.dumps({"benchmark": "local deterministic sequence analysis", "runs_per_size": 3, "results": results,
                      "note": "Illustrative single-machine timings, not a service-level guarantee."}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

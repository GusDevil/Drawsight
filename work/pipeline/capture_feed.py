"""Preserve the exact IRCC response already fetched by the production machine."""

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path


def capture(work, output, url, data):
    module_path = Path(work) / "model_lab/source_monitor.py"
    spec = importlib.util.spec_from_file_location("drawsight_source_monitor", module_path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load source monitor from {module_path}")
    monitor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(monitor)
    source = next((s for s in monitor.SOURCES if s["id"] == "ircc_rounds_complete"), None)
    if source is None or source["url"] != url:
        raise ValueError("Production feed does not match the approved official source")
    checked_at = datetime.now(timezone.utc).isoformat()
    rows, state, blobs = monitor.check_sources([source], {}, checked_at, lambda _: data)
    if rows[0]["status"] == "unavailable":
        raise ValueError(rows[0]["error"])
    folder = Path(output)
    snapshots = folder / "snapshots"
    snapshots.mkdir(parents=True, exist_ok=True)
    for sha, content in blobs.items():
        target = snapshots / sha
        if target.exists() and target.read_bytes() != content:
            raise ValueError(f"Conflicting captured source bytes: {sha}")
        if not target.exists():
            target.write_bytes(content)
    report = {
        "checked_at": checked_at,
        "sources": rows,
        "known_coverage_gaps": monitor.GAPS,
        "note": "Captured from the production fetch; changes still require evidence verification.",
    }
    monitor.save_observation(folder, report)
    (folder / "latest_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (folder / "last_successful.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return rows[0]["sha256"]

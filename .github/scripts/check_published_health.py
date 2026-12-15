"""Check published machine and direct-feed freshness from an external runner."""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def validate(meta, forecasts, now):
    if meta.get("status") != "ok":
        raise ValueError(f"Published data is not healthy: {meta.get('status')!r}")
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Current time must include a timezone")
    if type(meta.get("fetch_failures")) is not int or meta["fetch_failures"] != 0:
        raise ValueError("Published direct-feed check has failures or unknown status")
    for field in ("last_check", "last_feed_ok"):
        value = meta.get(field)
        if not isinstance(value, str):
            raise ValueError(f"Published {field} is missing")
        try:
            stamp = datetime.fromisoformat(value)
        except ValueError as error:
            raise ValueError(f"Published {field} is invalid") from error
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=ZoneInfo("America/Toronto"))
        age = now.astimezone(timezone.utc) - stamp.astimezone(timezone.utc)
        if age > timedelta(hours=36) or age < -timedelta(minutes=10):
            raise ValueError(f"Published {field} is stale or future-dated: age={age}")
    healthcare = forecasts.get("healthcare", {}).get("by_week", [])
    rows = forecasts.get("types", {}).get("Healthcare", {}).get("next", {}).get("rows", [])
    if not healthcare or not rows:
        raise ValueError("Published healthcare forecasts are empty")
    return len(healthcare), len(rows)


def main(folder):
    folder = Path(folder)
    missing = [name for name in ("meta.json", "forecasts.json") if not (folder / name).is_file()]
    if missing:
        raise SystemExit(f"Cannot validate published health; browser fetch failed for: {', '.join(missing)}")
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    forecasts = json.loads((folder / "forecasts.json").read_text(encoding="utf-8"))
    try:
        weeks, rows = validate(meta, forecasts, datetime.now(timezone.utc))
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(f"Production health and direct-feed freshness OK; {weeks} healthcare weeks and {rows} rows published")


if __name__ == "__main__":
    main(sys.argv[1])

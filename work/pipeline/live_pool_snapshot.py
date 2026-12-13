"""Select archived pool observations for forward simulations only."""

import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd


FIELDS = ("dd17", "dd16", "dd15", "dd14", "dd13", "dd12", "dd11", "dd10",
          "dd8", "dd7", "dd6", "dd5", "dd4", "dd2", "dd1")


def select(ledger_path, history_path, now=None, *, require_round_order=True):
    ledger_path = Path(ledger_path)
    if not ledger_path.exists():
        return None
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    if ledger.get("schema_version") != 1 or not isinstance(ledger.get("observations"), list):
        raise ValueError("Invalid pool observation ledger")
    if not ledger["observations"]:
        return None
    snapshot = ledger["observations"][-1]
    counts = snapshot["counts"]
    if (not isinstance(counts, list) or len(counts) != len(FIELDS) or
            any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in counts) or not sum(counts)):
        raise ValueError("Invalid pool observation counts")
    day = date.fromisoformat(snapshot["as_of"])
    observed = datetime.fromisoformat(snapshot["observed_at"])
    if observed.tzinfo is None or observed.utcoffset() is None:
        raise ValueError("Pool observation time has no timezone")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None or observed > now:
        raise ValueError("Pool observation time is in the future or current time has no timezone")
    if day > observed.astimezone(ZoneInfo("America/Toronto")).date():
        raise ValueError("Pool observation predates its as-of date")
    canonical = json.dumps({"as_of": snapshot["as_of"], "counts": counts},
                           sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(canonical).hexdigest() != snapshot["snapshot_sha256"]:
        raise ValueError("Pool observation hash mismatch")
    if (not re.fullmatch(r"[0-9a-f]{64}", snapshot["archive_manifest_sha256"]) or
            not str(snapshot["archive_run_id"]).isascii() or not str(snapshot["archive_run_id"]).isdigit() or
            not str(snapshot["archive_attempt"]).isascii() or not str(snapshot["archive_attempt"]).isdigit()):
        raise ValueError("Invalid pool observation archive identity")
    history = pd.read_csv(history_path, parse_dates=["date", "asof"]).sort_values(["date", "round"])
    prior = history[history["asof"].notna()]
    if prior.empty:
        raise ValueError("Round history has no pool snapshot")
    latest = prior["asof"].max().date()
    if day < latest:
        return None
    matching = prior[prior["asof"].dt.date == day]
    if not matching.empty and [int(matching.iloc[0][field]) for field in FIELDS] == counts:
        return None
    if require_round_order and (history["date"].dt.date == day).any():
        raise ValueError("Pool snapshot and round on the same day have unknown order")
    return snapshot

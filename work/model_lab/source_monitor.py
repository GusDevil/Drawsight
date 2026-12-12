"""Check selected official sources for changes; never alter model parameters."""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCES = (
    {
        "id": "ircc_rounds",
        "topic": "draws and published pool distributions",
        "url": "https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_4_en.json",
        "format": "rounds_json",
    },
    {
        "id": "ircc_rounds_complete",
        "topic": "draws and published pool distributions, alternate feed",
        "url": "https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json",
        "format": "rounds_json",
    },
    {
        "id": "ircc_rounds_page",
        "topic": "draw announcements",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/submit-profile/rounds-invitations.html",
        "format": "html",
    },
    {
        "id": "ircc_fsw_requirements",
        "topic": "federal skilled worker program rules",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/who-can-apply/federal-skilled-workers.html",
        "format": "html",
    },
    {
        "id": "ircc_pnp_overview",
        "topic": "provincial nominee program overview",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/provincial-nominees/works.html",
        "format": "html",
    },
    {
        "id": "ircc_high_wage",
        "topic": "high-wage occupations for Express Entry",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/check-score/high-wage.html",
        "format": "html",
    },
    {
        "id": "ircc_crs_criteria",
        "topic": "comprehensive ranking system points criteria",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/check-score/crs-criteria.html",
        "format": "html",
    },
    {
        "id": "ircc_express_entry_changes",
        "topic": "changes to Express Entry points and job offers",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/changes.html",
        "format": "html",
    },
    {
        "id": "ircc_news",
        "topic": "federal immigration news",
        "url": "https://api.io.canada.ca/io-server/gc/news/en/v2?dept=departmentofcitizenshipandimmigration&sort=publishedDate&orderBy=desc&publishedDate%3E=2021-07-23&pick=50&format=atom",
        "format": "atom",
    },
    {
        "id": "ontario_pnp",
        "topic": "Ontario immigrant nomination program",
        "url": "https://www.ontario.ca/page/ontario-immigrant-nominee-program-oinp",
        "format": "html",
    },
    {
        "id": "ontario_pnp_2026_updates",
        "topic": "Ontario nominee program updates for 2026",
        "url": "https://www.ontario.ca/page/2026-ontario-immigrant-nominee-program-updates",
        "format": "html",
    },
    {
        "id": "statcan_noc_2021_v1",
        "topic": "occupation classification",
        "url": "https://www.statcan.gc.ca/en/subjects/standard/noc/2021/indexV1",
        "format": "html",
    },
    {
        "id": "statcan_immigrant_occupation_census",
        "topic": "immigrant occupation, education and age statistics",
        "url": "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810031601",
        "format": "html",
    },
    {
        "id": "statcan_labour_force_occupation_census",
        "topic": "occupation, education and age labour-force statistics",
        "url": "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810044901",
        "format": "html",
    },
    {
        "id": "statcan_wds_98100316",
        "topic": "immigrant occupation, education and age statistics (official WDS download)",
        "url": "https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/98100316/en",
        "format": "statcan_zip_csv",
    },
    {
        "id": "statcan_wds_98100449",
        "topic": "occupation, education and age labour-force statistics (official WDS download)",
        "url": "https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/98100449/en",
        "format": "statcan_zip_csv",
    },
)
GAPS = [
    "Federal CRS, all program and category rules are not comprehensively covered.",
    "Provincial and territorial nomination sources beyond Ontario and nomination allocations are not comprehensively covered.",
    "Immigration levels plans, other pool releases, processing changes and labour statistics are not comprehensively covered.",
    "A byte-level page change does not establish a policy change or quantify its effect.",
]
MAX_BYTES = 100_000_000


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if new.scheme != "https" or new.hostname != old.hostname:
            raise urllib.error.URLError("redirect to another host or non-HTTPS URL refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {
        "www.canada.ca", "api.io.canada.ca", "www.ontario.ca", "www.statcan.gc.ca", "www150.statcan.gc.ca"
    }:
        raise ValueError(f"Unapproved official source URL: {url}")
    request = urllib.request.Request(url, headers={
        "User-Agent": "DrawSight/1.0 (Express Entry forecasts; +https://expressentrydrawsight.com; contact@expressentrydrawsight.com)",
        "Accept": "application/json" if parsed.path.endswith(".json") else "*/*",
    })
    with urllib.request.build_opener(SameHostRedirect()).open(request, timeout=20) as response:
        data = response.read(MAX_BYTES + 1)
    if "/t1/wds/rest/getFullTableDownloadCSV/" in parsed.path:
        try:
            payload = json.loads(data)
            download_url = payload["object"]
            if payload["status"] != "SUCCESS":
                raise ValueError(f"Statistics Canada WDS status: {payload['status']}")
            target = urllib.parse.urlsplit(download_url)
            if (target.scheme != "https" or target.hostname != parsed.hostname
                    or not target.path.startswith("/n1/tbl/csv/")):
                raise ValueError("Statistics Canada returned an unapproved table download URL")
            download_request = urllib.request.Request(download_url, headers={
                "User-Agent": request.get_header("User-agent"), "Accept": "*/*",
            })
            with urllib.request.build_opener(SameHostRedirect()).open(download_request, timeout=30) as response:
                data = response.read(MAX_BYTES + 1)
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid Statistics Canada WDS download response") from exc
    if len(data) > MAX_BYTES:
        raise ValueError("Source response exceeds size limit")
    return data


def validate_content(source, data):
    if not data:
        raise ValueError("Empty response")
    if source["format"] == "rounds_json":
        payload = json.loads(data.decode("utf-8-sig"))
        rounds = payload.get("rounds") if isinstance(payload, dict) else None
        if not isinstance(rounds, list) or not rounds or not all(
            isinstance(row, dict) and row.get("drawDate") and row.get("drawNumber") for row in rounds
        ):
            raise ValueError("Invalid or empty IRCC rounds feed")
        numbers = set()
        for row in rounds:
            number = str(row["drawNumber"])
            if not re.fullmatch(r"[0-9]+[a-z]?", number) or number in numbers:
                raise ValueError("Invalid or duplicate IRCC round number")
            if not isinstance(row["drawDate"], str):
                raise ValueError("Invalid IRCC round date")
            date.fromisoformat(row["drawDate"])
            numbers.add(number)
    elif source["format"] == "atom":
        try:
            root = ET.fromstring(data)
        except ET.ParseError as exc:
            raise ValueError("Invalid Atom feed") from exc
        if root.tag != "{http://www.w3.org/2005/Atom}feed" or not root.findall(
            "{http://www.w3.org/2005/Atom}entry"
        ):
            raise ValueError("Invalid or empty Atom feed")
    elif source["format"] == "statcan_zip_csv":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                files = [info for info in archive.infolist()
                         if not info.is_dir() and info.filename.lower().endswith(".csv")]
                if len(files) != 1 or files[0].file_size > 250_000_000:
                    raise ValueError("Unexpected Statistics Canada table archive contents")
                with archive.open(files[0]) as binary:
                    text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
                    reader = csv.DictReader(text)
                    if not {"REF_DATE", "GEO", "VALUE"}.issubset(reader.fieldnames or ()):
                        raise ValueError("Statistics Canada CSV is missing expected data columns")
                    if next(reader, None) is None:
                        raise ValueError("Statistics Canada table CSV has no data rows")
        except (zipfile.BadZipFile, UnicodeError, csv.Error) as exc:
            raise ValueError("Invalid Statistics Canada table ZIP/CSV") from exc
    elif source["format"] == "html":
        text = data.decode("utf-8-sig").lower()
        if "<html" not in text or "<title" not in text:
            raise ValueError("Response is not a recognizable HTML page")
        title = text.split("<title", 1)[1].split("</title>", 1)[0]
        if any(phrase in title for phrase in ("access denied", "just a moment", "page not found")):
            raise ValueError("Source returned an error or challenge page")
    else:
        raise ValueError(f"Unknown source format: {source['format']}")


def rounds_summary(data, old_data=None):
    rows = json.loads(data.decode("utf-8-sig"))["rounds"]
    current = {str(row["drawNumber"]): row for row in rows}

    def number_key(number):
        match = re.fullmatch(r"([0-9]+)([a-z]?)", str(number))
        return int(match.group(1)), match.group(2)

    latest = max(rows, key=lambda row: (row["drawDate"], number_key(row["drawNumber"])))
    result = {
        "latest_draw_number": str(latest["drawNumber"]),
        "latest_draw_date": latest["drawDate"],
        "latest_draw_snapshot_as_of": latest.get("drawDistributionAsOn") or None,
    }
    if old_data is not None:
        old = {str(row["drawNumber"]): row for row in json.loads(old_data.decode("utf-8-sig"))["rounds"]}
        added = current.keys() - old.keys()
        removed = old.keys() - current.keys()
        revised = current.keys() & old.keys()
        missing = object()
        result["added_rounds"] = sorted(added, key=number_key)
        result["removed_rounds"] = sorted(removed, key=number_key)
        result["revised_rounds"] = [
            {"draw_number": number, "changed_fields": sorted(
                key for key in current[number].keys() | old[number].keys()
                if current[number].get(key, missing) != old[number].get(key, missing)
            )}
            for number in sorted(revised, key=number_key) if current[number] != old[number]
        ]
    return result


def check_sources(sources, previous, checked_at, get, get_saved=None):
    """Return reports and new good bytes; failure never replaces a prior good hash."""
    results, good_bytes, next_state = [], {}, dict(previous)
    for source in sources:
        source_id = source["id"]
        old = previous.get(source_id)
        if old is not None and old.get("url") != source["url"]:
            old = None
        try:
            data = get(source["url"])
            validate_content(source, data)
            old_data = None
            if old and source["format"] == "rounds_json" and get_saved:
                old_data = get_saved(old["sha256"])
                if hashlib.sha256(old_data).hexdigest() != old["sha256"]:
                    raise ValueError("Saved source snapshot hash mismatch")
                validate_content(source, old_data)
        except (urllib.error.URLError, TimeoutError, OSError, UnicodeError, ValueError) as exc:
            results.append({
                **source, "status": "unavailable", "checked_at": checked_at,
                "error": f"{type(exc).__name__}: {exc}",
                "last_successful_at": old.get("last_successful_at") if old else None,
            })
            continue
        digest = hashlib.sha256(data).hexdigest()
        status = "baseline" if old is None else ("unchanged" if old["sha256"] == digest else "changed")
        row = {
            **source, "status": status, "checked_at": checked_at, "sha256": digest,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "previous_sha256": old["sha256"] if old else None,
            "last_successful_at": checked_at,
        }
        if source["format"] == "rounds_json":
            row["rounds"] = rounds_summary(data, old_data)
        results.append(row)
        next_state[source_id] = {"url": source["url"], "sha256": digest, "last_successful_at": checked_at}
        good_bytes[digest] = data
    return results, next_state, good_bytes


def save_observation(state_dir, report):
    observations = state_dir / "observations"
    observations.mkdir(parents=True, exist_ok=True)
    path = observations / f"{uuid.uuid4().hex}.json"
    with path.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "work/model_lab/source_monitor")
    args = parser.parse_args()
    state_dir = args.state_dir.resolve()
    state_file = state_dir / "last_successful.json"
    previous = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    if not isinstance(previous, dict):
        raise ValueError("Source state must be a JSON object")
    checked_at = datetime.now(timezone.utc).isoformat()
    blob_dir = state_dir / "snapshots"
    results, new_state, data = check_sources(
        SOURCES, previous, checked_at, fetch, lambda digest: (blob_dir / digest).read_bytes()
    )
    state_dir.mkdir(parents=True, exist_ok=True)
    blob_dir.mkdir(exist_ok=True)
    for digest, content in data.items():
        (blob_dir / digest).write_bytes(content)
    if data:
        state_file.write_text(json.dumps(new_state, indent=2) + "\n", encoding="utf-8")
    report = {
        "checked_at": checked_at, "sources": results, "known_coverage_gaps": GAPS,
        "note": "Changes require source review; no evidence here automatically changes forecasts or rules.",
    }
    observation = save_observation(state_dir, report)
    report_file = state_dir / "latest_report.json"
    report_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for row in results:
        print(f"{row['id']}: {row['status']}")
    print(f"Report: {report_file}")
    print(f"Observation: {observation}")
    if any(row["status"] == "unavailable" for row in results):
        sys.exit(1)


if __name__ == "__main__":
    main()

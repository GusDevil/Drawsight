"""Check selected official sources for changes; never alter model parameters."""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCES = (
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
        "id": "ircc_category_selection",
        "topic": "Express Entry category eligibility and occupation lists",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/rounds-invitations/category-based-selection.html",
        "format": "html",
    },
    {
        "id": "ircc_cec_requirements",
        "topic": "Canadian Experience Class program rules",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/who-can-apply/canadian-experience-class.html",
        "format": "html",
    },
    {
        "id": "ircc_fst_requirements",
        "topic": "Federal Skilled Trades program rules",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/who-can-apply/federal-skilled-trades.html",
        "format": "html",
    },
    {
        "id": "ircc_language_tests",
        "topic": "Express Entry language test requirements",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/documents/language-test.html",
        "format": "html",
    },
    {
        "id": "ircc_pnp_express_entry",
        "topic": "Express Entry provincial nominations",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/provincial-nominees/express-entry.html",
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
        "id": "ircc_proof_of_funds",
        "topic": "Express Entry proof of funds amounts",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/documents/proof-funds.html",
        "format": "html",
    },
    {
        "id": "ircc_ee_documents",
        "topic": "Express Entry documents needed after an invitation",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/documents.html",
        "format": "html",
    },
    {
        "id": "ircc_levels",
        "topic": "immigration levels plan",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/corporate/mandate/corporate-initiatives/levels/",
        "format": "html",
    },
    {
        "id": "ircc_levels_supplementary_2027",
        "topic": "2027-2029 levels plan targets by program",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/corporate/immigration-system/levels/supplementary-immigration-levels-2027-2029.html",
        "format": "html",
    },
    {
        "id": "ircc_measures",
        "topic": "time-limited measure for 2027: workers and humanitarian cohorts",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/corporate/immigration-system/measures.html",
        "format": "html",
    },
    {
        "id": "ircc_representative_penalties",
        "topic": "penalties for unauthorized paid immigration advice",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/corporate/partners-service-providers/break-rules-advice-representation.html",
        "format": "html",
    },
    {
        "id": "ircc_fee_list",
        "topic": "IRCC fee list: permanent residence and biometrics fees",
        "url": "https://www.ircc.canada.ca/english/information/fees/fees.asp",   # fetch() takes www.ircc.canada.ca only
        "format": "html",
    },
    {
        "id": "ircc_pr_fees_2026",
        "topic": "notice: permanent residence fees increasing on April 30, 2026",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/news/notices/permanent-residence-fees-increasing.html",
        "format": "html",
    },
    {
        "id": "ircc_fraud_online",
        "topic": "online and telephone immigration scams: what IRCC never does",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/protect-fraud/internet-email-telephone.html",
        "format": "html",
    },
    {
        "id": "ircc_fraud_newcomers",
        "topic": "fraud targeting newcomers: what IRCC employees will never ask for",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/protect-fraud/newcomers.html",
        "format": "html",
    },
    {
        "id": "ircc_report_fraud",
        "topic": "how to report immigration fraud or abuse",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/protect-fraud/report-fraud.html",
        "format": "html",
    },
    {
        "id": "ircc_category_consultations_2026",
        "topic": "consultation on 2027 Express Entry categories",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/corporate/transparency/consultations/2026-consultations-express-entry-selection.html",
        "format": "html",
    },
    {
        "id": "ircc_ee_ministerial_instructions",
        "topic": "Express Entry ministerial instructions and amendments",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/corporate/mandate/policies-operational-instructions-agreements/ministerial-instructions/express-entry-application-management-system.html",
        "format": "html",
    },
    {
        "id": "ircc_eca",
        "topic": "educational credential assessment for Express Entry",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/documents/education-assessed.html",
        "format": "html",
    },
    {
        "id": "ircc_apply_pr",
        "topic": "applying for permanent residence after an Express Entry invitation",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/apply-permanent-residence.html",
        "format": "html",
    },
    {
        "id": "ircc_submit_profile",
        "topic": "submitting and updating an Express Entry profile",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/submit-profile.html",
        "format": "html",
    },
    {
        "id": "ircc_processing_times",
        "topic": "processing times tool page",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/application/check-processing-times.html",
        "format": "html",
    },
    {
        "id": "bc_pnp_skills",
        "topic": "British Columbia nominee program skills streams and the Express Entry BC option",
        "url": "https://www.welcomebc.ca/Immigrate-to-B-C/Skills-Immigration",
        "format": "html",
    },
    {
        "id": "alberta_aaip",
        "topic": "Alberta Advantage Immigration Program streams, including the Alberta Express Entry Stream",
        "url": "https://www.alberta.ca/live-permanently-in-alberta",
        "format": "html",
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
        "id": "statcan_wds_98100316",
        "topic": "metadata for immigrant occupation, education and age statistics (official WDS)",
        "url": "https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata?productId=98100316",
        "format": "statcan_wds_metadata",
    },
    {
        "id": "statcan_wds_98100449",
        "topic": "metadata for occupation, education and age labour-force statistics (official WDS)",
        "url": "https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata?productId=98100449",
        "format": "statcan_wds_metadata",
    },
    {
        "id": "statcan_wds_data_98100316",
        "topic": "bounded latest census observation for immigrant occupation, education and age (official WDS)",
        "url": "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromCubePidCoordAndLatestNPeriods?productId=98100316&coordinate=1.1.1.1.1.1.1&latestN=1",
        "format": "statcan_wds_data",
    },
    {
        "id": "statcan_wds_data_98100449",
        "topic": "bounded latest census observation for occupation, education and age labour force (official WDS)",
        "url": "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromCubePidCoordAndLatestNPeriods?productId=98100449&coordinate=1.1.1.1.1.1&latestN=1",
        "format": "statcan_wds_data",
    },
    {
        "id": "ircc_candidates_age_csv",
        "topic": "candidate age by year, destination and invitation category; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_Candidates-AgeGroup.csv",
        "format": "ircc_candidates_age_csv",
    },
    {
        "id": "ircc_candidates_canadian_education_csv",
        "topic": "invited-candidate Canadian education by year and destination; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-CdnEduLvl.csv",
        "format": "ircc_candidates_attribute_csv",
        "attribute": "EN_CANADIAN_EDUCATION_LEVEL",
    },
    {
        "id": "ircc_candidates_foreign_education_csv",
        "topic": "invited-candidate foreign education by year and destination; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-FrnEduLvl.csv",
        "format": "ircc_candidates_attribute_csv",
        "attribute": "EN_FOREIGN_EDUCATION_LEVEL",
    },
    {
        "id": "ircc_candidates_ita_score_csv",
        "topic": "invited-candidate CRS score by year and destination; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-ITA_score.csv",
        "format": "ircc_candidates_attribute_csv",
        "attribute": "EN_ITA_SCORE",
    },
    {
        "id": "ircc_candidates_occupation_cec_csv",
        "topic": "CEC invitee occupation by year and destination; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_CEC.csv",
        "format": "ircc_candidates_attribute_csv",
        "attribute": "EN_OCCUPATION",
    },
    {
        "id": "ircc_candidates_occupation_fsw_csv",
        "topic": "FSW invitee occupation by year and destination; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_FSW.csv",
        "format": "ircc_candidates_attribute_csv",
        "attribute": "EN_OCCUPATION",
    },
    {
        "id": "ircc_candidates_occupation_fst_csv",
        "topic": "FST invitee occupation by year and destination; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_FST.csv",
        "format": "ircc_candidates_attribute_csv",
        "attribute": "EN_OCCUPATION",
    },
    {
        "id": "ircc_candidates_occupation_pnp_csv",
        "topic": "PNP invitee occupation by year and destination; not an active-pool census",
        "url": "https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_PNP.csv",
        "format": "ircc_candidates_attribute_csv",
        "attribute": "EN_OCCUPATION",
    },
    {
        "id": "ircc_candidates_catalog",
        "topic": "official metadata for the candidate dataset",
        "url": "https://open.canada.ca/data/api/3/action/package_show?id=593e9165-c6ce-4f9b-b519-03d315f92cd4",
        "format": "ircc_candidates_catalog",
    },
    {
        "id": "canada_ati_dataset_latest",
        "topic": "latest bilingual completed access-to-information summary via the official CKAN datastore",
        "url": "https://open.canada.ca/data/api/3/action/datastore_search?resource_id=19383ca2-b01a-487d-88f7-e1ffbc7d39c2&limit=1&sort=year%20desc%2Cmonth%20desc",
        "format": "canada_ati_datastore",
    },
    {
        "id": "ircc_completed_ati",
        "topic": "IRCC completed access-to-information requests landing page",
        "url": "https://www.canada.ca/en/immigration-refugees-citizenship/corporate/transparency/access-information-privacy/completed-requests.html",
        "format": "html",
    },
)
GAPS = [
    "Federal CRS, all program and category rules are not comprehensively covered.",
    "Provincial and territorial nomination sources beyond Ontario, British Columbia and Alberta, and nomination allocations, are not comprehensively covered.",
    "Other pool releases, processing times, the Canada Gazette and labour statistics are not comprehensively covered.",
    "A byte-level page change does not establish a policy change or quantify its effect.",
    "Full Statistics Canada table archives exceed the configured capture limit; only bounded WDS metadata and aggregate coordinates are captured.",
]
MAX_BYTES = 100_000_000
FETCH_ATTEMPTS = 3


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if new.scheme != "https" or new.hostname != old.hostname:
            raise urllib.error.URLError("redirect to another host or non-HTTPS URL refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {
        "www.canada.ca", "www.ircc.canada.ca", "open.canada.ca", "api.io.canada.ca",
        "www.ontario.ca", "www.welcomebc.ca", "www.alberta.ca", "www.statcan.gc.ca", "www150.statcan.gc.ca"
    }:
        raise ValueError(f"Unapproved official source URL: {url}")
    body = None
    headers = {
        "User-Agent": "DrawSight/1.0 (Express Entry forecasts; +https://expressentrydrawsight.com; contact@expressentrydrawsight.com)",
        "Accept": "application/json" if parsed.path.endswith((".json", "/datastore_search", "/getCubeMetadata")) or "getDataFromCubePidCoord" in parsed.path else "*/*",
    }
    if parsed.path.endswith("/getCubeMetadata"):
        product_ids = urllib.parse.parse_qs(parsed.query).get("productId", [])
        if len(product_ids) != 1 or not re.fullmatch(r"[0-9]{8}", product_ids[0]):
            raise ValueError("Statistics Canada metadata request requires one valid product ID")
        body = json.dumps([{"productId": int(product_ids[0])}]).encode()
        headers["Content-Type"] = "application/json"
    elif "getDataFromCubePidCoordAndLatestNPeriods" in parsed.path:
        product_ids = urllib.parse.parse_qs(parsed.query).get("productId", [])
        coordinates = urllib.parse.parse_qs(parsed.query).get("coordinate", [])
        latest = urllib.parse.parse_qs(parsed.query).get("latestN", [])
        if len(product_ids) != 1 or not re.fullmatch(r"[0-9]{8}", product_ids[0]):
            raise ValueError("Statistics Canada data request requires one valid product ID")
        if len(coordinates) != 1 or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", coordinates[0]):
            raise ValueError("Statistics Canada data request requires a valid coordinate")
        if len(latest) != 1 or not re.fullmatch(r"[1-9][0-9]*", latest[0]) or int(latest[0]) > 10:
            raise ValueError("Statistics Canada data request requires latestN from 1 to 10")
        coordinate = coordinates[0].split(".")
        coordinate = ".".join((coordinate + ["0"] * 10)[:10])
        body = json.dumps([{
            "productId": int(product_ids[0]),
            "coordinate": coordinate,
            "latestN": int(latest[0]),
        }]).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers)
    for attempt in range(FETCH_ATTEMPTS):
        try:
            with urllib.request.build_opener(SameHostRedirect()).open(request, timeout=20) as response:
                data = response.read(MAX_BYTES + 1)
            break
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt == FETCH_ATTEMPTS - 1:
                raise
            time.sleep(0.5 * (2 ** attempt))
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
            keys = sorted(payload) if isinstance(payload, dict) else type(payload).__name__
            raise ValueError(f"Invalid or empty IRCC rounds feed (top-level={keys})")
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
    elif source["format"] == "statcan_wds_metadata":
        try:
            result = json.loads(data)
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid Statistics Canada metadata response") from exc
        if isinstance(result, list) and len(result) == 1:
            result = result[0]
        if not isinstance(result, dict) or result.get("status") != "SUCCESS" or not result.get("object"):
            status = result.get("status") if isinstance(result, dict) else type(result).__name__
            raise ValueError(f"Statistics Canada metadata request did not succeed (status={status!r})")
    elif source["format"] == "statcan_wds_data":
        try:
            result = json.loads(data)
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid Statistics Canada data response") from exc
        if isinstance(result, list) and len(result) == 1:
            result = result[0]
        if not isinstance(result, dict) or result.get("status") != "SUCCESS" or not isinstance(result.get("object"), (dict, list)):
            status = result.get("status") if isinstance(result, dict) else type(result).__name__
            raise ValueError(f"Statistics Canada data request did not succeed (status={status!r})")
    elif source["format"] == "ircc_candidates_age_csv":
        rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter="\t")
        required = {"EN_YEAR", "EN_PROVINCE_TERRITORY", "EN_INVITATION_CATEGORY", "EN_AGE", "TOTAL"}
        if not rows.fieldnames or not required.issubset(rows.fieldnames):
            raise ValueError("Invalid candidate age data header")
        count = 0
        for row in rows:
            if (None in row or not re.fullmatch(r"20[0-9]{2}", row["EN_YEAR"] or "")
                    or not all(row[key] for key in ("EN_PROVINCE_TERRITORY", "EN_INVITATION_CATEGORY", "EN_AGE"))
                    or not re.fullmatch(r"(?:--|[0-9]+)", row["TOTAL"] or "")):
                raise ValueError("Invalid candidate age data row")
            count += 1
        if not count:
            raise ValueError("Empty candidate age data")
    elif source["format"] == "ircc_candidates_attribute_csv":
        attribute = source.get("attribute")
        if not isinstance(attribute, str) or not re.fullmatch(r"EN_[A-Z0-9_]+", attribute):
            raise ValueError("Invalid candidate attribute field")
        rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter="\t")
        required = {"EN_YEAR", "EN_PROVINCE_TERRITORY", attribute, "TOTAL"}
        if not rows.fieldnames or not required.issubset(rows.fieldnames):
            raise ValueError("Invalid candidate attribute data header")
        count = 0
        for row in rows:
            if (None in row or not re.fullmatch(r"20[0-9]{2}", row["EN_YEAR"] or "")
                    or not row["EN_PROVINCE_TERRITORY"] or not row[attribute]
                    or not re.fullmatch(r"(?:--|[0-9]+)", row["TOTAL"] or "")):
                raise ValueError("Invalid candidate attribute data row")
            count += 1
        if not count:
            raise ValueError("Empty candidate attribute data")
    elif source["format"] == "ircc_candidates_catalog":
        payload = json.loads(data.decode("utf-8-sig"))
        result = payload.get("result") if isinstance(payload, dict) else None
        if (not isinstance(payload, dict) or payload.get("success") is not True or not isinstance(result, dict)
                or result.get("id") != "593e9165-c6ce-4f9b-b519-03d315f92cd4"):
            raise ValueError("Invalid candidate dataset catalog response")
    elif source["format"] == "canada_ati_datastore":
        try:
            payload = json.loads(data.decode("utf-8-sig"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid ATI datastore response") from exc
        result = payload.get("result") if isinstance(payload, dict) else None
        fields = result.get("fields") if isinstance(result, dict) else None
        records = result.get("records") if isinstance(result, dict) else None
        field_names = {field.get("id") for field in fields if isinstance(field, dict)} if isinstance(fields, list) else set()
        required_fields = {"year", "month", "request_number", "summary_en", "summary_fr"}
        if (not isinstance(payload, dict) or payload.get("success") is not True or not isinstance(result, dict)
                or result.get("resource_id") != "19383ca2-b01a-487d-88f7-e1ffbc7d39c2"
                or not required_fields.issubset(field_names) or not isinstance(records, list) or not records):
            raise ValueError("ATI datastore response is missing the expected published resource")
        latest = records[0]
        if not isinstance(latest, dict):
            raise ValueError("Invalid latest ATI datastore record")
        try:
            year, month = int(latest["year"]), int(latest["month"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Latest ATI datastore record has an invalid year or month") from exc
        if not 2011 <= year <= date.today().year or not 1 <= month <= 12:
            raise ValueError("Latest ATI datastore record has an invalid year or month")
        if not all(isinstance(latest.get(key), str) and latest[key].strip()
                   for key in ("request_number", "summary_en", "summary_fr")):
            raise ValueError("Latest ATI datastore record is missing bilingual summary content")
    elif source["format"] in ("html", "canada_ati_index"):
        text = data.decode("utf-8-sig").lower()
        if "<html" not in text or "<title" not in text:
            raise ValueError("Response is not a recognizable HTML page")
        title = text.split("<title", 1)[1].split("</title>", 1)[0]
        if any(phrase in title for phrase in ("access denied", "just a moment", "page not found")):
            raise ValueError("Source returned an error or challenge page")
        if source["format"] == "canada_ati_index" and "/search/ati" not in text:
            raise ValueError("Response is not a recognizable ATI search index")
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

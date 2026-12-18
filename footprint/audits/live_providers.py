import csv
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date
from http.client import HTTPException
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .models import ProviderOutcome
from .providers import ProviderResult


Source = ProviderOutcome.Source
Status = ProviderOutcome.Status
CASE_INSENSITIVE_PROFILE_HOSTS = {"github.com", "gitlab.com", "gitea.com"}
WMN_RULES = json.loads(Path(__file__).with_name("whatsmyname-sites.json").read_text(encoding="utf-8"))["sites"]
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
WMN_WORKERS = 48
WMN_TIMEOUT = 75
SHERLOCK_TIMEOUT = 110
LIVE_TIMEOUT = max(WMN_TIMEOUT, SHERLOCK_TIMEOUT) + 5


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def http_get(url, timeout, headers=None):
    request = Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "DigitalFootprintCheck/1.0",
        **(headers or {}),
    })
    try:
        response = build_opener(NoRedirects()).open(request, timeout=timeout)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise ValueError("Provider response exceeded size limit")
        if headers is None:
            return response.code, body.decode("utf-8")
        encoding = response.headers.get_content_charset() or "utf-8"
        return response.code, body.decode(encoding, errors="replace")


def unavailable(source):
    return ProviderResult(source, Status.UNAVAILABLE, [])


def profile_result(source, findings, resolved, total):
    if resolved == 0:
        return unavailable(source)
    status = Status.SUCCESS if resolved == total else Status.PARTIAL
    return ProviderResult(source, status, list(findings.values()))


def xposedornot(email):
    query = urlencode({"email": email})
    code, body = http_get(f"https://api.xposedornot.com/v1/breach-analytics?{query}", timeout=5)
    if code != 200:
        return unavailable(Source.XPOSEDORNOT)
    payload = json.loads(body)
    exposed = payload["ExposedBreaches"]
    if exposed is None and payload["BreachesSummary"]["site"] == "":
        return ProviderResult(Source.XPOSEDORNOT, Status.SUCCESS, [])

    records = exposed["breaches_details"]
    if not isinstance(records, list) or not records:
        raise ValueError("Missing breach details")
    findings = {}
    for record in records:
        name = record["breach"].strip()
        if not name:
            raise ValueError("Missing breach name")
        exposed_types = record.get("xposed_data") or ""
        year_or_date = str(record.get("xposed_date") or "").strip()
        finding = {
            "id": name.casefold(),
            "name": name,
            "exposed": list(dict.fromkeys(
                item.strip() for item in exposed_types.split(";") if item.strip()
            )),
        }
        if re.fullmatch(r"[0-9]{4}", year_or_date):
            finding["year"] = year_or_date
        elif re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", year_or_date):
            finding["date"] = date.fromisoformat(year_or_date).isoformat()
        findings[finding["id"]] = finding
    return ProviderResult(Source.XPOSEDORNOT, Status.SUCCESS, list(findings.values()))


def profile_url(value, username):
    if len(value) > 500 or re.search(r"[\s\x00-\x1f\x7f\\]", value):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None:
            return None
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname.removeprefix("www.")
    if (
        host in CASE_INSENSITIVE_PROFILE_HOSTS and port is None
        and parts.path.rstrip("/").casefold() == f"/{username.casefold()}"
        and not parts.query and not parts.fragment
    ):
        # Preserve the keys used by existing reports and profile decisions.
        return f"https://{host}/{username.lower()}"
    return urlunsplit(parts._replace(netloc=parts.netloc.lower(), path=parts.path or "/"))


def matches_wmn_rule(marker, body, compact_json):
    if marker == "[]":
        return compact_json == marker
    return marker in body or (compact_json is not None and marker in compact_json)


def check_wmn_rule(rule, username):
    account = username.translate(str.maketrans("", "", rule.get("strip_bad_char", "")))
    if not account:
        return True, None
    encoded = quote(account, safe="")
    check_url = rule["uri_check"].replace("{account}", encoded)
    headers = {"Accept": "*/*", **rule.get("headers", {})}
    try:
        code, body = http_get(check_url, timeout=4, headers=headers)
    except (OSError, HTTPException, ValueError, LookupError):
        return False, None
    if code == 429 or code >= 500:
        return False, None
    compact_json = None
    if body.lstrip().startswith(("[", "{")):
        try:
            compact_json = json.dumps(json.loads(body), separators=(",", ":"), ensure_ascii=False)
        except (ValueError, RecursionError):
            pass
    missing = rule["m_string"]
    if code == rule["m_code"] and (missing or code != rule["e_code"]):
        if matches_wmn_rule(missing, body, compact_json):
            return True, None
    if code == rule["e_code"] and matches_wmn_rule(rule["e_string"], body, compact_json):
        url = profile_url(rule.get("uri_pretty", rule["uri_check"]).replace("{account}", encoded), account)
        if url:
            return True, {"id": url, "name": rule["name"]}
    return False, None


def whatsmyname(username):
    findings = {}
    resolved = 0
    executor = ThreadPoolExecutor(max_workers=WMN_WORKERS)
    try:
        jobs = [executor.submit(check_wmn_rule, rule, username) for rule in WMN_RULES]
        finished, _ = wait(jobs, timeout=WMN_TIMEOUT)
        for job in jobs:
            if job in finished:
                checked, finding = job.result()
                resolved += checked
                if finding:
                    findings.setdefault(finding["id"], finding)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
    return profile_result(Source.WHATSMYNAME, findings, resolved, len(WMN_RULES))


def sherlock(username):
    # Sherlock uses the username as the CSV filename.
    if PureWindowsPath(f"{username}.csv").is_reserved():
        return unavailable(Source.SHERLOCK)
    with TemporaryDirectory(prefix="footprint-sherlock-") as directory:
        command = [
            sys.executable, "-B", "-m", "sherlock_project",
            "--local", "--csv", "--print-all", "--no-color", "--nsfw", "--timeout", "4",
        ]
        command.extend(["--", username])
        subprocess.run(
            command, cwd=directory, check=True, timeout=SHERLOCK_TIMEOUT, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        with (Path(directory) / f"{username}.csv").open(encoding="utf-8", newline="") as handle:
            return parse_sherlock_csv(handle, username)


def parse_sherlock_csv(handle, username):
    rows = csv.DictReader(handle, strict=True)
    required = {"name", "username", "url_user", "exists", "http_status"}
    if not required.issubset(rows.fieldnames or []):
        raise ValueError("Sherlock CSV is missing required columns")
    findings = {}
    resolved = set()
    sites = set()
    for row in rows:
        site = row["name"]
        if not site or row["username"] != username or any(
            row[column] is None for column in required
        ):
            raise ValueError("Unexpected Sherlock result")
        sites.add(site)
        status = row["exists"]
        code = row["http_status"]
        if status == "Claimed" and re.fullmatch(r"2[0-9]{2}", code):
            url = profile_url(row["url_user"], username)
            if url:
                findings.setdefault(url, {"id": url, "name": site})
                resolved.add(site)
        elif status == "Illegal" or (
            status == "Available" and re.fullmatch(r"[23][0-9]{2}|40[04]|410", code)
        ):
            resolved.add(site)
    return profile_result(Source.SHERLOCK, findings, len(resolved), len(sites))


def live_results(username, email):
    checks = (
        (Source.SHERLOCK, sherlock, username),
        (Source.WHATSMYNAME, whatsmyname, username),
        (Source.XPOSEDORNOT, xposedornot, email),
    )
    executor = ThreadPoolExecutor(max_workers=len(checks))
    try:
        futures = {source: executor.submit(check, value) for source, check, value in checks}
        finished, _ = wait(futures.values(), timeout=LIVE_TIMEOUT)
        results = []
        for source, future in futures.items():
            if future not in finished:
                results.append(unavailable(source))
                continue
            try:
                results.append(future.result())
            except (OSError, HTTPException, subprocess.SubprocessError, csv.Error,
                    ValueError, KeyError, TypeError, AttributeError):
                # Exceptions can contain the account identifiers sent to providers.
                results.append(unavailable(source))
        return results
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

"""Collect public BambooHR listings and check their requisition-specific application forms."""

import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .boards import Destination, Posting, Vacancy, html_lines, json_response, qualifications
from .http import CheckError, allowed_url
from .text import compact


def locations(row):
    result = []
    for place in (row.get("atsLocation") or {}, row.get("location") or {}):
        terms = (
            place.get("city"), place.get("province") or place.get("state"),
            place.get("country") or place.get("addressCountry"),
        )
        label = ", ".join(value for value in terms if isinstance(value, str) and value.strip())
        if label and label not in result:
            result.append(label)
    return result


class BambooHR:
    def __init__(self, source, client):
        self.client = client
        self.board = source["board"].rstrip("/")
        parsed = urlsplit(self.board)
        self.job_hosts = {parsed.netloc}
        if not allowed_url(self.board, self.job_hosts) or not re.fullmatch(
            r"[a-z0-9-]+\.bamboohr\.com", parsed.netloc
        ) or parsed.path != "/careers" or parsed.query:
            raise ValueError(f"Invalid BambooHR board for {source['id']}")
        self.listed = set()

    def discover(self):
        self.listed.clear()
        url = f"{self.board}/list"
        response = self.client.get(url, self.job_hosts)
        if response.url != url:
            raise CheckError("BambooHR list redirected elsewhere")
        data = json_response(response, "BambooHR vacancy list")
        try:
            rows = data["result"]
            if not isinstance(rows, list) or data["meta"]["totalCount"] != len(rows):
                raise ValueError
            for row in rows:
                identifier = str(row["id"])
                if not identifier.isascii() or not identifier.isdecimal() or identifier in self.listed:
                    raise ValueError
                self.listed.add(identifier)
                yield Vacancy(identifier, compact(row["jobOpeningName"]), row.get("employmentStatusLabel") or "", "",
                              tuple(locations(row)))
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise CheckError("Invalid or incomplete BambooHR vacancy list") from exc

    def _detail(self, identifier):
        url = f"{self.board}/{identifier}"
        response = self.client.get(f"{url}/detail", self.job_hosts)
        if response.status in (404, 410):
            return None
        if response.url != f"{url}/detail":
            raise CheckError("BambooHR detail redirected away from the requisition")
        try:
            data = json_response(response, "BambooHR requisition")["result"]
            job = data["jobOpening"]
            if (job["jobOpeningShareUrl"].rstrip("/") != url or not isinstance(job["jobOpeningStatus"], str)
                    or not isinstance(job["jobOpeningName"], str)):
                raise ValueError
            return data
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise CheckError("Unrecognized BambooHR requisition") from exc

    def detail(self, identifier):
        data = self._detail(identifier)
        if not data:
            return None
        job = data["jobOpening"]
        lines = html_lines(job.get("description") or "")
        url = job["jobOpeningShareUrl"]
        location_type = "remote" if job.get("isRemote") is True else None
        return Posting(compact(job["jobOpeningName"]), job.get("employmentStatusLabel") or "",
                       url, url, locations(job), None, location_type, [job.get("departmentLabel")],
                       lines, qualifications(lines), None)

    def verify(self, identifier, posting_url, application_url):
        url = f"{self.board}/{identifier}"
        try:
            data = self._detail(identifier)
            if data and data["jobOpening"]["jobOpeningStatus"].casefold() in {"closed", "filled", "archived"}:
                closed = Destination("closed", "BambooHR marks the requisition closed")
                return closed, closed
            if any(value.rstrip("/") != url for value in (posting_url, application_url)):
                raise CheckError("BambooHR destinations do not identify the requisition")
            response = self.client.get(application_url, self.job_hosts)
            if response.status in (404, 410) and not data:
                repeated = self.client.get(application_url, self.job_hosts)
                if repeated.status in (404, 410):
                    return (Destination("missing", "BambooHR requisition no longer exists"),
                            Destination("gone", f"BambooHR application returned HTTP {repeated.status} twice"))
            if not data and identifier not in self.listed and response.status == 200 and response.url.rstrip("/") == self.board:
                return (Destination("missing", "BambooHR requisition is absent from both public feeds"),
                        Destination("gone", "BambooHR application redirected to the general careers board"))
            if not (data and data["jobOpening"]["jobOpeningStatus"].casefold() == "open" and data.get("formFields")
                    and response.status == 200 and response.url.rstrip("/") == url
                    and BeautifulSoup(response.body, "html.parser").select_one("#poData")):
                raise CheckError("BambooHR application or active requisition could not be verified")
            opened = Destination("open", url=response.url)
            return opened, opened
        except CheckError as exc:
            pending = Destination("pending", str(exc))
            return pending, pending

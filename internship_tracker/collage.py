"""Collage vacancy collection via the feed used by its public careers embed."""

import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .boards import Posting, Vacancy, WebDestinations, board_path_matches, html_lines, json_response, qualifications
from .http import CheckError, allowed_url

JOB_HOST = "secure.collage.co"
API_HOST = "api.collage.co"


class Collage(WebDestinations):
    def __init__(self, source, client):
        self.client = client
        self.job_hosts = {JOB_HOST}
        self.tenant = urlsplit(source["board"]).path.removeprefix("/jobs/").strip("/")
        if not allowed_url(source["board"], self.job_hosts) or not re.fullmatch(r"[\w-]+", self.tenant):
            raise ValueError(f"Invalid Collage board for {source['id']}")
        self.rows = {}
        self.complete = False

    def matches(self, url, identifier, application):
        suffix = "/apply" if application else ""
        return board_path_matches(url, self.job_hosts, f"/jobs/{self.tenant}/{identifier}{suffix}")

    def discover(self):
        url = f"https://{API_HOST}/v1/positions/{self.tenant}"
        response = self.client.get(url, {API_HOST})
        if response.url != url:
            raise CheckError("Collage redirected away from its public vacancy feed")
        data = json_response(response, "Collage API")
        try:
            rows = data["positions"]
            if not isinstance(rows, list):
                raise ValueError("Invalid positions list")
            for row in rows:
                identifier = str(row["id"])
                title = row.get("title") or ""
                if not identifier.isdecimal() or not isinstance(title, str) or not self.matches(row["hostedUrl"], identifier, False):
                    raise ValueError("Invalid Collage posting")
                lines = html_lines(row.get("description") or "")
                self.rows[identifier] = (row, lines)
                yield Vacancy(identifier, title, row.get("employmentType") or "", "\n".join(lines),
                              (row["location"],) if row.get("location") else ())
        except (KeyError, TypeError, ValueError) as exc:
            raise CheckError("Unrecognized Collage feed") from exc
        self.complete = True

    def detail(self, identifier):
        if identifier not in self.rows:
            if self.complete:
                return None
            raise CheckError("Collage's feed did not finish")
        row, lines = self.rows[identifier]
        url, apply = row.get("hostedUrl"), row.get("applyUrl")
        if not lines or not self.matches(apply, identifier, True):
            raise CheckError("Missing Collage description or application")
        response = self.client.get(url, self.job_hosts)
        if response.status in (404, 410):
            return None
        if response.status != 200 or not self.matches(response.url, identifier, False):
            raise CheckError("Could not open the Collage posting")
        soup = BeautifulSoup(response.body, "html.parser")
        header = soup.select_one(".ATS-commitment-and-location")
        pay = [s for s in header.stripped_strings if "$" in s] if header else []
        lines = [*lines, *(f"Compensation: {amount}" for amount in pay)]
        return Posting(row.get("title") or "", row.get("employmentType") or "", url, apply,
                       [row["location"]] if row.get("location") else [], None, None,
                       [row["department"]] if row.get("department") else [], lines, qualifications(lines), None)

    @staticmethod
    def posting_open(soup):
        return bool(soup.select_one("h1.ATS-position-title-main, .ATS-position-header h1"))

    @staticmethod
    def application_open(soup, identifier):
        return bool(soup.select_one(".ATS-position-header h1") and soup.select_one("#cr-job-application"))

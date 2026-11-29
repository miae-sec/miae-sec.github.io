"""Official Greenhouse Job Board API with live embedded application checks."""

import re
from urllib.parse import urlsplit

from .boards import Posting, Vacancy, WebDestinations, board_path_matches, html_lines, json_response, qualifications
from .http import CheckError, allowed_url

BOARD_HOSTS = {"job-boards.greenhouse.io", "boards.greenhouse.io"}
API_HOST = "boards-api.greenhouse.io"


class Greenhouse(WebDestinations):
    def __init__(self, source, client):
        self.client = client
        self.tenant = urlsplit(source["board"]).path.strip("/")
        if not allowed_url(source["board"], BOARD_HOSTS) or not re.fullmatch(r"[\w-]+", self.tenant):
            raise ValueError(f"Invalid Greenhouse board for {source['id']}")
        self.job_hosts = BOARD_HOSTS
        self.api = f"https://{API_HOST}/v1/boards/{self.tenant}/jobs"

    def matches(self, url, identifier, application):
        return board_path_matches(url, self.job_hosts, f"/{self.tenant}/jobs/{identifier}")

    def _get(self, url):
        response = self.client.get(url, {API_HOST})
        if urlsplit(url) != urlsplit(response.url):
            raise CheckError("Greenhouse API redirected from the requested resource")
        return response

    def discover(self):
        data = json_response(self._get(self.api + "?content=true"), "Greenhouse API")
        try:
            rows = data["jobs"]
            if not isinstance(rows, list) or data["meta"]["total"] != len(rows):
                raise ValueError("Incomplete job board")
            vacancies = [self._vacancy(row) for row in rows]
        except (TypeError, KeyError, ValueError) as exc:
            raise CheckError("Invalid or incomplete Greenhouse job board") from exc
        yield from vacancies

    def _vacancy(self, row):
        identifier, title = str(row["id"]), row.get("title") or ""
        if not identifier.isdecimal() or not isinstance(title, str) or not self.matches(row["absolute_url"], identifier, False):
            raise ValueError("Invalid Greenhouse job identity")
        location = (row.get("location") or {}).get("name")
        description = "\n".join(html_lines(row.get("content") or ""))
        return Vacancy(identifier, title, "", description, (location,) if location else ())

    def detail(self, identifier):
        response = self._get(f"{self.api}/{identifier}?questions=true")
        if response.status in (404, 410):
            return None
        row = json_response(response, "Greenhouse detail")
        try:
            vacancy = self._vacancy(row)
            if vacancy.requisition_id != identifier or not vacancy.description or not isinstance(row["questions"], list):
                raise ValueError("Missing requisition or application schema")
            lines = vacancy.description.splitlines()
            if row.get("application_deadline"):
                lines.append(f"Application deadline: {row['application_deadline']}")
            departments = [department["name"] for department in row.get("departments", [])]
            url = row["absolute_url"]
            return Posting(vacancy.title, "", url, url, list(vacancy.locations), None, None,
                           departments, lines, qualifications(lines), None, company=row.get("company_name"))
        except (TypeError, KeyError, ValueError) as exc:
            raise CheckError("Unrecognized Greenhouse requisition schema") from exc

    @staticmethod
    def posting_open(soup):
        return bool(soup.select_one("h1.section-header, .job-post h1"))

    @staticmethod
    def application_open(soup, identifier):
        return bool(soup.select_one("form#application-form input[type=email], form#application-form input#email"))

"""Collect the employer-linked JazzHR career board and hosted job forms."""

import json
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .boards import Posting, Vacancy, WebDestinations, html_lines, qualifications
from .http import CheckError, allowed_url
from .text import compact, fold

JOB_PATH = re.compile(r"/apply/([A-Za-z0-9]+)/[^/]+/?")
AEROSPACE_GROUP = re.compile(
    r"\b(?:within|for|join(?:ing)?|reporting to)\s+(?:(?:its|our|the)\s+)?"
    r"aerospace component manufacturing group\b"
)


def posting_data(soup):
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or "")
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("@type") == "JobPosting":
            return data
    return {}


class JazzHR(WebDestinations):
    def __init__(self, source, client):
        self.client = client
        self.board = source["board"]
        parsed = urlsplit(self.board)
        self.job_hosts = {parsed.netloc}
        if not allowed_url(self.board, self.job_hosts) or not re.fullmatch(
            r"[a-z0-9-]+\.applytojob\.com", parsed.netloc
        ) or parsed.path.rstrip("/") != "/apply" or parsed.query:
            raise ValueError(f"Invalid JazzHR board for {source['id']}")
        self.rows = {}
        self.complete = False

    def matches(self, url, identifier, application):
        match = JOB_PATH.fullmatch(urlsplit(url).path)
        return allowed_url(url, self.job_hosts) and bool(match and match[1] == identifier)

    def discover(self):
        response = self.client.get(self.board, self.job_hosts)
        if response.status != 200 or urlsplit(response.url).path.rstrip("/") != "/apply":
            raise CheckError(f"JazzHR board unavailable (HTTP {response.status})")
        soup = BeautifulSoup(response.body, "html.parser")
        section = soup.select_one(".job-board-list .jobs-list")
        if not section:
            raise CheckError("JazzHR openings section was absent")
        for row in section.select(".list-group-item"):
            link = row.select_one("h3 a[href]")
            url = urljoin(response.url, link["href"]) if link else ""
            match = JOB_PATH.fullmatch(urlsplit(url).path)
            if not match or not allowed_url(url, self.job_hosts) or match[1] in self.rows:
                raise CheckError("Invalid or repeated JazzHR vacancy")
            identifier = match[1]
            department = row.select_one(".fa-sitemap")
            self.rows[identifier] = (url, department.parent.get_text(" ", strip=True) if department else "")
            place = row.select_one(".fa-map-marker")
            yield Vacancy(identifier, link.get_text(" ", strip=True), "", "",
                          (place.parent.get_text(" ", strip=True),) if place else ())
        if section.select_one(".pagination, a[rel=next]"):
            raise CheckError("Unexpected pagination on the JazzHR board")
        if not self.rows and not re.search(r"\b(?:no|don't have any) (?:open |current )?(?:positions|openings|jobs)\b",
                                           section.get_text(" ", strip=True), re.I):
            raise CheckError("JazzHR board had neither openings nor an explicit empty state")
        self.complete = True

    def detail(self, identifier):
        url, department = self.rows.get(identifier, (None, ""))
        if not url:
            if self.complete:
                return None
            raise CheckError("JazzHR discovery did not finish")
        response = self.client.get(url, self.job_hosts)
        if response.status in (404, 410):
            return None
        if response.status != 200 or not self.matches(response.url, identifier, False):
            raise CheckError("JazzHR posting unavailable")
        soup = BeautifulSoup(response.body, "html.parser")
        job = posting_data(soup)
        description = soup.select_one("#job-description")
        if not description or not job.get("title") or not self.matches(job.get("url") or "", identifier, False):
            raise CheckError("JazzHR posting content did not identify the requisition")
        lines = html_lines(str(description))
        if job.get("validThrough"):
            lines.append(f"Valid through: {job['validThrough']}")
        places = job.get("jobLocation") or []
        places = places if isinstance(places, list) else [places]
        locations = []
        for place in places:
            address = place.get("address") or {}
            locations.append(", ".join(filter(None, (address.get("addressLocality"), address.get("addressRegion"),
                                                      address.get("addressCountry")))))
        divisions = [department] if department else []
        if any(AEROSPACE_GROUP.search(fold(line)) for line in lines):
            divisions.append("Aerospace Component Manufacturing Group")
        employer = (job.get("hiringOrganization") or {}).get("name")
        return Posting(compact(job["title"]), job.get("employmentType") or "", response.url, response.url, locations,
                       None, None, divisions, lines, qualifications(lines), None, company=employer)

    @staticmethod
    def posting_open(soup):
        return bool(soup.select_one("#job-description") and posting_data(soup).get("title"))

    def application_open(self, soup, identifier):
        form = soup.select_one("form#form_submit_new_resume[action]")
        field = form.select_one('input[name="resumator-job-value"]') if form else None
        return bool(field and field.get("value") == identifier
                    and self.matches(urljoin(self.board, form["action"]), identifier, True))

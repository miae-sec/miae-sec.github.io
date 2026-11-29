"""Collector for Lever's documented public Postings API."""

import json
import re
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from uuid import UUID

from bs4 import BeautifulSoup

from .boards import Destination, Posting, Vacancy
from .eligibility import CLOSED, QUALIFICATIONS, fold
from .http import CheckError, allowed_url

PAGE_SIZE = 25
MAX_PAGES = 100
REGIONS = {
    "jobs.lever.co": "api.lever.co",
    "jobs.eu.lever.co": "api.eu.lever.co",
}


def vacancy(data):
    try:
        identifier = data["id"]
        if str(UUID(identifier)) != identifier:
            raise ValueError("Noncanonical posting ID")
        title, commitment = data.get("text") or "", data["categories"].get("commitment") or ""
        description = data.get("descriptionPlain") or ""
        if not isinstance(title, str) or not isinstance(commitment, str) or not isinstance(description, str):
            raise ValueError("Invalid title, commitment, or description")
        return Vacancy(identifier, title, commitment, description)
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise CheckError("Unrecognized Lever vacancy schema") from exc


def posting(data):
    header = vacancy(data)
    try:
        category = data["categories"]
        locations = [category.get("location"), *(category.get("allLocations") or [])]
        divisions = [category.get("team"), category.get("department")]
        lines = []
        for field in ("descriptionPlain", "additionalPlain", "salaryDescriptionPlain"):
            value = data.get(field)
            if value:
                lines.extend(value.splitlines())
        qualification_lines = []
        for section in data.get("lists") or []:
            name = section["text"]
            markup = BeautifulSoup(section["content"], "html.parser")
            items = [entry.get_text(" ", strip=True) for entry in markup.select("li")]
            if not items and markup.get_text(strip=True):
                items = [markup.get_text(" ", strip=True)]
            lines.extend([name, *items])
            if QUALIFICATIONS.search(fold(name)):
                qualification_lines.extend(items)
        salary = data.get("salaryRange")
        if not lines or (salary is not None and not isinstance(salary, dict)):
            raise ValueError("Missing posting details or invalid salary")
        if not all(isinstance(value, str) for value in (*filter(None, locations), *filter(None, divisions))):
            raise ValueError("Invalid location or division")
        return Posting(
            header.title, header.commitment, data["hostedUrl"], data["applyUrl"],
            list(dict.fromkeys(filter(None, locations))), data.get("country"),
            data.get("workplaceType"), [value for value in divisions if value], lines,
            qualification_lines, salary,
        )
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise CheckError("Unrecognized Lever posting detail schema") from exc


class Lever:
    def __init__(self, source, client):
        self.client = client
        board = urlsplit(source["board"])
        slug = board.path.strip("/")
        if not allowed_url(source["board"], REGIONS) or not re.fullmatch(r"[a-zA-Z0-9_-]+", slug) or board.query:
            raise ValueError(f"Invalid Lever board for {source['id']}")
        self.jobs_host = board.netloc
        self.api_host = REGIONS[self.jobs_host]
        self.api = f"https://{self.api_host}/v0/postings/{slug}"
        self.board_path = f"/{slug}"

    def _api_get(self, url):
        response = self.client.get(url, {self.api_host})
        requested, received = urlsplit(url), urlsplit(response.url)
        received_query = parse_qs(received.query)
        if requested.path != received.path or any(
            received_query.get(key) != value for key, value in parse_qs(requested.query).items()
        ):
            raise CheckError("Lever API redirected away from the requested feed or requisition")
        return response

    @staticmethod
    def _json(response):
        if response.status != 200:
            raise CheckError(f"Lever API returned HTTP {response.status}")
        try:
            return json.loads(response.body)
        except (UnicodeError, ValueError) as exc:
            raise CheckError("Invalid JSON from Lever API") from exc

    def discover(self):
        """Yield every page. A failure after yielding still marks the scan incomplete."""
        seen_pages = set()
        for page in range(MAX_PAGES):
            query = urlencode({"mode": "json", "limit": PAGE_SIZE, "skip": page * PAGE_SIZE})
            data = self._json(self._api_get(f"{self.api}?{query}"))
            if not isinstance(data, list) or len(data) > PAGE_SIZE:
                raise CheckError("Unrecognized Lever collection page")
            rows = [vacancy(item) for item in data]
            signature = tuple(sorted((row.requisition_id, row.title) for row in rows))
            if signature and signature in seen_pages:
                raise CheckError("Lever pagination returned a repeated page")
            seen_pages.add(signature)
            yield from rows
            if len(data) < PAGE_SIZE:
                return
        raise CheckError("Lever pagination limit reached before the end of the board")

    def detail(self, identifier):
        response = self._api_get(f"{self.api}/{identifier}?mode=json")
        if response.status in (404, 410):
            return None
        data = self._json(response)
        if vacancy(data).requisition_id != identifier:
            raise CheckError("Lever detail belongs to a different requisition")
        role = posting(data)
        if not self._matches(role.posting_url, identifier, "") or not self._matches(role.apply_url, identifier, "/apply"):
            raise CheckError("Lever detail links are outside the expected requisition")
        return role

    def _matches(self, url, identifier, suffix):
        return (
            isinstance(url, str) and allowed_url(url, {self.jobs_host})
            and urlsplit(url).path.rstrip("/") == f"{self.board_path}/{identifier}{suffix}"
        )

    def _check_page(self, url, identifier, application):
        response = self.client.get(url, {self.jobs_host})
        if response.status in (404, 410):
            if not application:
                return Destination("missing", f"Official posting returned HTTP {response.status}")
            repeat = self.client.get(response.url, {self.jobs_host})
            if repeat.status in (404, 410):
                return Destination("gone", f"Official application returned HTTP {repeat.status} twice")
            response = repeat
        if response.status != 200:
            raise CheckError(f"Official {'application' if application else 'posting'} returned HTTP {response.status}")
        soup = BeautifulSoup(response.body, "html.parser")
        body = soup.body or soup
        # A functioning application form supplies stronger evidence than generic footer copy.
        visible = body.get_text(" ", strip=True)
        if CLOSED.search(fold(visible)):
            return Destination("closed", f"Employer marks the {'application' if application else 'posting'} closed")
        if not self._matches(response.url, identifier, "/apply" if application else ""):
            return Destination("moved", "Official URL redirected away from the requisition")
        if application:
            form = soup.select_one("form#application-form")
            if not form or not form.select_one('input[name="email"]'):
                raise CheckError("Expected requisition application form was missing")
            return Destination("open", url=response.url)
        if not soup.select_one(".posting-headline h2"):
            raise CheckError("Expected requisition posting was missing")
        button = soup.select_one('a[data-qa="show-page-apply"][href], a.postings-btn[href]')
        hint = urljoin(response.url, button["href"]) if button else None
        if hint and not self._matches(hint, identifier, "/apply"):
            raise CheckError("Posting Apply button does not identify the expected requisition")
        return Destination("open", url=response.url, application_hint=hint)

    def verify(self, identifier, posting_url, application_url):
        """Check both destinations, allowing a posting-advertised application replacement."""
        results = []
        for url, application in ((posting_url, False), (application_url, True)):
            try:
                results.append(self._check_page(url, identifier, application))
            except CheckError as exc:
                results.append(Destination("pending", str(exc)))
        job, application = results
        if job.application_hint and job.application_hint != application_url and application.status != "open":
            try:
                replacement = self._check_page(job.application_hint, identifier, application=True)
            except CheckError as exc:
                return job, Destination("pending", str(exc))
            if replacement.status == "open":
                return job, replacement
        return job, application

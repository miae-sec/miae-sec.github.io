"""Shared posting fields and application checks for the official boards."""

from dataclasses import dataclass
import json
import re
from html import unescape
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .eligibility import CLOSED, QUALIFICATIONS, fold
from .http import CheckError, allowed_url

@dataclass(frozen=True)
class Vacancy:
    requisition_id: str
    title: str
    commitment: str
    description: str
    locations: tuple[str, ...] = ()


@dataclass(frozen=True)
class Posting:
    title: str
    commitment: str
    posting_url: str
    apply_url: str
    locations: list[str]
    country: str | None
    workplace: str | None
    divisions: list[str]
    lines: list[str]
    qualification_lines: list[str]
    salary_range: dict | None
    company: str | None = None


@dataclass(frozen=True)
class Destination:
    status: str
    reason: str | None = None
    url: str | None = None
    application_hint: str | None = None


def html_lines(markup):
    soup = BeautifulSoup(unescape(markup), "html.parser")
    for element in soup.select("br"):
        element.replace_with("\n")
    for block in soup.select("p, li, h1, h2, h3, h4, div, tr"):
        block.insert_before("\n")
        block.insert_after("\n")
    return [line.strip() for line in soup.get_text(" ").splitlines() if line.strip()]


def qualifications(lines):
    result = []
    in_section = False
    for line in lines:
        if len(line) < 100 and QUALIFICATIONS.search(fold(line)):
            in_section = True
        elif len(line) < 100 and re.search(r"\b(?:responsibilities|what we offer|benefits|about us|avantages)\b", fold(line)):
            in_section = False
        elif in_section:
            result.append(line)
    return result


def json_response(response, kind):
    if response.status != 200:
        raise CheckError(f"{kind} HTTP {response.status}")
    try:
        return json.loads(response.body)
    except (ValueError, UnicodeError) as exc:
        raise CheckError(f"Invalid {kind} JSON") from exc


class WebDestinations:
    """Recheck identity, active posting and application evidence using read-only requests."""

    def verify(self, identifier, posting_url, application_url):
        if posting_url == application_url:
            posted, applied = self._verify(identifier, posting_url, application=True, combined=True)
            return posted, applied
        posted, _ = self._verify(identifier, posting_url)
        _, applied = self._verify(identifier, application_url, application=True)
        return posted, applied

    def _verify(self, identifier, url, application=False, combined=False):
        try:
            response = self.client.get(url, self.job_hosts)
            if response.status in (404, 410) and application:
                response = self.client.get(response.url, self.job_hosts)
            if response.status in (404, 410):
                posted = Destination("missing", f"Official posting returned HTTP {response.status}")
                return posted, Destination("gone", f"Official application returned HTTP {response.status} twice")
            if response.status != 200:
                raise CheckError(f"Official job page returned HTTP {response.status}")
            soup = BeautifulSoup(response.body, "html.parser")
            if CLOSED.search(fold((soup.body or soup).get_text(" ", strip=True))):
                closed = Destination("closed", "Employer marks the requisition closed")
                return closed, closed
            if not self.matches(response.url, identifier, application):
                moved = Destination("moved", "Official URL redirected away from the requisition")
                return moved, moved
            pending = Destination("pending", "Expected posting or application evidence was missing")
            opened = Destination("open", url=response.url)
            if combined:
                return (opened if self.posting_open(soup) else pending,
                        opened if self.application_open(soup, identifier) else pending)
            if application:
                return pending, opened if self.application_open(soup, identifier) else pending
            return (opened if self.posting_open(soup) else pending), pending
        except CheckError as exc:
            pending = Destination("pending", str(exc))
            return pending, pending


def board_path_matches(url, job_hosts, expected_path):
    return isinstance(url, str) and allowed_url(url, job_hosts) and urlsplit(url).path.rstrip("/") == expected_path

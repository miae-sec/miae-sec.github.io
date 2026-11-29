"""Collect requisitions from Maritime Launch Services' public careers page."""

import re
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from .boards import Posting, Vacancy, WebDestinations, html_lines, qualifications
from .http import CheckError, allowed_url

JOB_PATH = re.compile(r"/careers/(?P<id>[A-Za-z0-9_-]+)/?$")


class MaritimeLaunch(WebDestinations):
    def __init__(self, source, client):
        self.client = client
        self.board = source["board"]
        self.job_hosts = {"www.maritimelaunch.com", "maritimelaunch.com"}
        if not allowed_url(self.board, self.job_hosts) or urlsplit(self.board).path.rstrip("/") != "/careers":
            raise ValueError("Invalid Maritime Launch careers URL")
        self.rows = {}
        self.complete = False

    def matches(self, url, identifier, application):
        match = JOB_PATH.fullmatch(urlsplit(url).path)
        return allowed_url(url, self.job_hosts) and bool(match and match["id"].lower() == identifier)

    def discover(self):
        response = self.client.get(self.board, self.job_hosts)
        if response.status != 200 or urlsplit(response.url).path.rstrip("/") != "/careers":
            raise CheckError(f"Maritime Launch board unavailable (HTTP {response.status})")
        soup = BeautifulSoup(response.body, "html.parser")
        heading = soup.find("h2", string=re.compile(r"Current openings", re.I))
        section = heading.find_parent("section") if heading else None
        if not section:
            raise CheckError("Maritime Launch openings section was missing")
        for link in section.select('a[href^="/careers/"]'):
            url = urljoin(response.url, link["href"])
            match = JOB_PATH.fullmatch(urlsplit(url).path)
            if not match or not allowed_url(url, self.job_hosts):
                raise CheckError("Unexpected Maritime Launch job URL")
            identifier = match["id"].lower()
            if identifier not in self.rows:
                self.rows[identifier] = url
                title = link.get_text(" ", strip=True)
                if identifier == "future-opportunities":
                    title = "Future Opportunities – General Applications"
                yield Vacancy(identifier, title, "", "")
        if not self.rows and not re.search(r"no (?:current |open )?(?:openings|positions|roles)", section.get_text(" ", strip=True), re.I):
            raise CheckError("Maritime Launch openings have neither links nor an explicit empty state")
        self.complete = True

    def detail(self, identifier):
        url = self.rows.get(identifier)
        if not url:
            if self.complete:
                return None
            raise CheckError("Maritime Launch discovery did not finish")
        response = self.client.get(url, self.job_hosts)
        if response.status in (404, 410):
            return None
        if response.status != 200 or not self.matches(response.url, identifier, False):
            raise CheckError("Maritime Launch posting unavailable")
        soup = BeautifulSoup(response.body, "html.parser")
        article = soup.select_one("article")
        if not article or not article.h1:
            raise CheckError("Maritime Launch posting content was missing")
        pin = article.select_one(".lucide-map-pin")
        locations = [pin.parent.get_text(" ", strip=True)] if pin else []
        lines = html_lines(str(article))
        return Posting(article.h1.get_text(" ", strip=True), "", response.url, response.url,
                       locations, None, None, [], lines, qualifications(lines), None)

    @staticmethod
    def posting_open(soup):
        return bool(soup.select_one("article h1"))

    @staticmethod
    def application_open(soup, identifier):
        for link in soup.select('article a[href^="mailto:"]'):
            url = urlsplit(link["href"])
            if url.path.lower().endswith("@maritimelaunch.com") and parse_qs(url.query).get("subject"):
                return True
        return False

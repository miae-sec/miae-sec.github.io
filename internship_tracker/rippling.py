"""Read the public Rippling ATS/HiringThing board and job application markup."""

import json
import re
from urllib.parse import urlencode, urljoin, urlsplit

from bs4 import BeautifulSoup

from .boards import Posting, Vacancy, WebDestinations, html_lines, qualifications
from .http import CheckError, allowed_url

JOB_PATH = re.compile(r"/job/(?P<id>\d+)/[^/]+/?$")


class Rippling(WebDestinations):
    def __init__(self, source, client):
        self.client = client
        self.board = source["board"]
        host = urlsplit(self.board).netloc
        if not allowed_url(self.board, {host}) or not host.endswith(".rippling-ats.com"):
            raise ValueError(f"Invalid Rippling ATS board for {source['id']}")
        self.job_hosts = {host}
        self.rows = {}
        self.complete = False

    def matches(self, url, identifier, application):
        match = JOB_PATH.fullmatch(urlsplit(url).path)
        return allowed_url(url, self.job_hosts) and bool(match and match["id"] == identifier)

    def discover(self):
        response = self.client.get(self.board, self.job_hosts)
        if response.status != 200 or urlsplit(response.url).path not in ("", "/"):
            raise CheckError(f"Rippling ATS board could not be loaded (HTTP {response.status})")
        soup = BeautifulSoup(response.body, "html.parser")
        links = soup.select("a.mobile-apply-link[href]")
        if not soup.find("h1", string=re.compile("Career Opportunities", re.I)):
            raise CheckError("Unrecognized Rippling ATS board")
        if not links and not re.search(r"no (?:current |open )?(?:positions|opportunities|job openings)", soup.get_text(" ", strip=True), re.I):
            raise CheckError("Rippling ATS board has neither job links nor an explicit empty state")
        for link in links:
            url = urljoin(response.url, link["href"])
            match = JOB_PATH.fullmatch(urlsplit(url).path)
            if not match or not allowed_url(url, self.job_hosts):
                raise CheckError("Unexpected link on Rippling ATS board")
            identifier = match["id"]
            self.rows[identifier] = url
            yield Vacancy(identifier, link.get_text(" ", strip=True), "", "")
        self.complete = True

    def detail(self, identifier):
        url = self.rows.get(identifier)
        if not url:
            if self.complete:
                return None
            raise CheckError("Rippling ATS discovery did not finish")
        response = self.client.get(url, self.job_hosts)
        if response.status in (404, 410):
            return None
        if response.status != 200 or not self.matches(response.url, identifier, False):
            raise CheckError("Rippling ATS requisition unavailable")
        soup = BeautifulSoup(response.body, "html.parser")
        try:
            job = next(
                data for script in soup.select('script[type="application/ld+json"]')
                if (data := json.loads(script.get_text()))["@type"] == "JobPosting"
            )
            places = job.get("jobLocation") or []
            places = places if isinstance(places, list) else [places]
            addresses = [place["address"] for place in places]
            locations = [", ".join(filter(None, (address.get("addressLocality"), address.get("addressRegion"))))
                         for address in addresses]
            lines = html_lines(job["description"])
            if job.get("validThrough"):
                lines.append(f"Valid through: {job['validThrough']}")
            remote_only = "remote" if job.get("jobLocationType") == "TELECOMMUTE" else None
            employer = (job.get("hiringOrganization") or {}).get("name")
            return Posting(job.get("title") or "", job.get("employmentType") or "", response.url, response.url,
                           locations, None, remote_only, [], lines, qualifications(lines), None, company=employer)
        except (AttributeError, StopIteration, TypeError, KeyError, ValueError) as exc:
            raise CheckError("Unrecognized Rippling ATS requisition") from exc

    @staticmethod
    def posting_open(soup):
        return bool(soup.select_one('script[type="application/ld+json"]'))

    @staticmethod
    def application_open(soup, identifier):
        button = soup.select_one('[data-react-class$=".ApplyButtonGroup"]')
        if not button or not soup.select_one("#application-form-container"):
            return False
        try:
            props = json.loads(button["data-react-props"])
            job = props["jobObj"]["table"]
            return (
                str(job["id"]) == identifier
                and props["formID"] == "application-form-container"
                and not job["hidden?"]
            )
        except (TypeError, KeyError, ValueError):
            return False


class RipplingHosted(WebDestinations):
    """Read published job data from Rippling's server-rendered careers pages."""

    def __init__(self, source, client):
        self.client = client
        self.board = source["board"]
        self.job_hosts = {"ats.rippling.com"}
        match = re.fullmatch(r"/(?:[a-z]{2}-[A-Z]{2}/)?([\w-]+)/jobs/?", urlsplit(self.board).path)
        if not match or not allowed_url(self.board, self.job_hosts):
            raise ValueError(f"Invalid Rippling hosted board for {source['id']}")
        self.tenant = match[1]
        self.urls = {}

    def matches(self, url, identifier, application):
        if not allowed_url(url, self.job_hosts):
            return False
        path = re.sub(r"^/[a-z]{2}-[A-Z]{2}/", "/", urlsplit(url).path)
        return path.rstrip("/") == f"/{self.tenant}/jobs/{identifier}"

    def _props(self, soup):
        try:
            data = json.loads(soup.select_one("#__NEXT_DATA__").string)
            if data["query"]["jobBoardSlug"] != self.tenant:
                raise ValueError("Wrong Rippling tenant")
            return data["props"]["pageProps"]
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise CheckError("Unrecognized Rippling hosted board content") from exc

    def discover(self):
        expected_total = None
        page_size = 20
        for page in range(100):
            query = urlencode({"page": page, "pageSize": page_size})
            response = self.client.get(f"{self.board}?{query}", self.job_hosts)
            if response.status != 200:
                raise CheckError(f"Rippling hosted board HTTP {response.status}")
            props = self._props(BeautifulSoup(response.body, "html.parser"))
            try:
                data = next(
                    item["state"]["data"] for item in props["dehydratedState"]["queries"]
                    if item["queryKey"][:3] == ["board", self.tenant, "job-posts"]
                )
                rows, total = data["items"], data["totalItems"]
                if expected_total is None:
                    expected_total = total
                if (
                    total != expected_total or data["page"] != page or data["pageSize"] != page_size
                    or len(rows) != max(0, min(page_size, total - page * page_size))
                ):
                    raise CheckError("Rippling hosted board changed or returned incomplete pagination")
                for item in rows:
                    identifier, url = item["id"], item["url"]
                    if not re.fullmatch(r"[\da-f-]{36}", identifier) or not self.matches(url, identifier, False):
                        raise ValueError("Invalid Rippling hosted requisition identity")
                    if identifier in self.urls:
                        raise CheckError("Rippling hosted board repeated a requisition during pagination")
                    self.urls[identifier] = url
                    # The list lacks descriptions. Leave location screening to the detail page.
                    yield Vacancy(identifier, (item.get("name") or "").strip(), "", "")
            except (KeyError, StopIteration, TypeError, ValueError) as exc:
                raise CheckError("Unrecognized Rippling hosted vacancy list") from exc
            if len(self.urls) == expected_total:
                return
        raise CheckError("Rippling hosted board pagination limit reached")

    def detail(self, identifier):
        url = self.urls.get(identifier) or f"{self.board.rstrip('/')}/{identifier}"
        response = self.client.get(url, self.job_hosts)
        if response.status in (404, 410) or (
            response.status == 200 and "rr_message=job_not_found" in urlsplit(response.url).query
        ):
            return None
        if response.status != 200 or not self.matches(response.url, identifier, False):
            raise CheckError("Rippling hosted requisition unavailable")
        soup = BeautifulSoup(response.body, "html.parser")
        job = self._props(soup).get("apiData", {}).get("jobPost")
        try:
            if job["uuid"] != identifier:
                raise ValueError("Rippling hosted detail belongs to a different requisition")
            description = job["description"]
            lines = html_lines(description["role"]) if isinstance(description, dict) else html_lines(description)
            locations = job["workLocations"]
            divisions = [job["department"]["name"]] if job.get("department") else []
            employment = (job.get("employmentType") or {}).get("id", "")
            return Posting((job.get("name") or "").strip(), employment, response.url, response.url, locations,
                           None, None, divisions, lines, qualifications(lines), None, company=job.get("companyName"))
        except (KeyError, TypeError, ValueError) as exc:
            raise CheckError("Unrecognized Rippling hosted requisition data") from exc

    @staticmethod
    def posting_open(soup):
        return bool(soup.select_one("h1, h2") and soup.select_one("#__NEXT_DATA__"))

    def application_open(self, soup, identifier):
        job = self._props(soup).get("apiData", {}).get("jobPost") or {}
        application = job.get("activeJobApplication") or {}
        return (
            job.get("uuid") == identifier and bool(application.get("basicQuestions"))
            and any(re.search(r"\b(?:apply|postuler)\b", button.get_text(" ", strip=True), re.I)
                    for button in soup.select("button"))
        )

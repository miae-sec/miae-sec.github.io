"""Read-only HTTP client for configured public job boards."""

import time
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

USER_AGENT = "MIAE-Internship-Tracker"
MAX_BYTES = 24 * 1024 * 1024


class CheckError(Exception):
    """The request or its response could not be verified."""


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    body: bytes


class NoAutomaticRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def allowed_url(url, hosts):
    parsed = urlsplit(url)
    return (
        parsed.scheme == "https"
        and parsed.netloc in hosts
        and not parsed.fragment
    )


class HttpClient:
    def __init__(self):
        self.opener = build_opener(NoAutomaticRedirect())
        self.next_request = {}
        self.robots = {}
        self.backoff = {}

    def _request(self, url, delay):
        host = urlsplit(url).netloc
        if host in self.backoff:
            raise CheckError(self.backoff[host])
        time.sleep(max(0, self.next_request.get(host, 0) - time.monotonic()))
        self.next_request[host] = time.monotonic() + delay
        request = Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with self.opener.open(request, timeout=15) as response:
                body = response.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise CheckError(f"Response too large from {host}")
                return Response(url, response.status, body), None
        except HTTPError as exc:
            with exc:
                if exc.code == 429 or (exc.code == 503 and exc.headers.get("Retry-After")):
                    self.backoff[host] = f"HTTP {exc.code} from {host}; deferred for this run"
                return Response(url, exc.code, b""), exc.headers.get("Location")
        except (HTTPException, OSError) as exc:
            raise CheckError(f"Request failed for {host}: {exc}") from exc

    def _rules(self, host):
        if host not in self.robots:
            response, _ = self._request(f"https://{host}/robots.txt", 1.2)
            rules = RobotFileParser()
            if response.status == 200:
                rules.parse(response.body.decode("utf-8", errors="replace").splitlines())
            elif response.status in (404, 410):
                rules.parse([])
            else:
                raise CheckError(f"Cannot verify crawler rules for {host}: HTTP {response.status}")
            self.robots[host] = rules
        return self.robots[host]

    def get(self, url, hosts):
        for _ in range(6):
            if not allowed_url(url, hosts):
                raise CheckError("Request or redirect outside configured official hosts")
            host = urlsplit(url).netloc
            rules = self._rules(host)
            if not rules.can_fetch(USER_AGENT, url):
                raise CheckError(f"Crawler rules disallow the URL on {host}")
            delay = max(1.2, rules.crawl_delay(USER_AGENT) or 0)
            response, location = self._request(url, delay)
            if response.status not in (301, 302, 303, 307, 308) or not location:
                return response
            url = urljoin(url, location)
        raise CheckError("Too many redirects")

"""Collect Oracle Candidate Experience requisitions from the public employer portal."""

import re
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup

from .boards import Destination, Posting, Vacancy, html_lines, json_response, qualifications
from .http import CheckError, allowed_url
from .text import compact, fold

SITE_PATH = re.compile(r"/hcmUI/CandidateExperience/[a-z-]+/sites/([A-Za-z0-9_]+)/?")
API_PATH = "/hcmRestApi/resources/latest"


def employment(job):
    return " ".join(value for key in ("JobType", "WorkerType", "ContractType", "JobSchedule")
                    if isinstance(value := job.get(key), str))


class OracleCandidateExperience:
    def __init__(self, source, client):
        self.client = client
        self.board = source["board"].rstrip("/")
        parsed = urlsplit(self.board)
        self.job_hosts = {parsed.netloc}
        match = SITE_PATH.fullmatch(parsed.path)
        if not allowed_url(self.board, self.job_hosts) or not parsed.netloc.endswith(".oraclecloud.com") or not match or parsed.query:
            raise ValueError(f"Invalid Oracle Candidate Experience site for {source['id']}")
        self.host = f"https://{parsed.netloc}"
        self.site = match[1]
        self.listed = set()

    def _api(self, resource, *, expand, finder, parameters):
        text = finder + ";" + ",".join(f"{key}={value}" for key, value in parameters.items())
        query = urlencode({"onlyData": "true", "expand": expand, "finder": text})
        url = f"{self.host}{API_PATH}/{resource}?{query}"
        response = self.client.get(url, self.job_hosts)
        if response.url != url:
            raise CheckError("Oracle Candidate Experience API redirected unexpectedly")
        return json_response(response, "Oracle Candidate Experience")

    def discover(self):
        total = None
        limit = 25
        self.listed.clear()
        for offset in range(0, 5000, limit):
            data = self._api("recruitingCEJobRequisitions", expand="requisitionList.secondaryLocations",
                             finder="findReqs", parameters={"siteNumber": self.site, "limit": limit, "offset": offset})
            try:
                batch, = data["items"]
                if total is None:
                    total = int(batch["TotalJobsCount"])
                rows = batch.get("requisitionList")
                if (int(batch["Offset"]) != offset or int(batch["Limit"]) != limit or batch["SiteNumber"] != self.site
                        or int(batch["TotalJobsCount"]) != total or not isinstance(rows, list)
                        or len(rows) != max(0, min(limit, total - offset))):
                    raise ValueError
                for job in rows:
                    identifier = str(job["Id"])
                    if not identifier.isascii() or not identifier.isdecimal() or identifier in self.listed:
                        raise ValueError
                    self.listed.add(identifier)
                    description = "\n".join(html_lines(job.get("ShortDescriptionStr") or ""))
                    yield Vacancy(identifier, compact(job["Title"]), employment(job), description,
                                  (job["PrimaryLocation"],) if job.get("PrimaryLocation") else ())
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise CheckError("Oracle board returned invalid or incomplete pagination") from exc
            if len(self.listed) == total:
                return
        raise CheckError("Oracle board pagination limit reached")

    def _detail(self, identifier):
        data = self._api("recruitingCEJobRequisitionDetails", expand="all", finder="ById",
                         parameters={"Id": identifier, "siteNumber": self.site})
        try:
            rows = data["items"]
            if rows == []:
                return None
            job, = rows
            if str(job["Id"]) != identifier or not job["Title"]:
                raise ValueError
            return job
        except (KeyError, TypeError, ValueError) as exc:
            raise CheckError("Oracle detail could not identify the requisition") from exc

    def detail(self, identifier):
        job = self._detail(identifier)
        if not job:
            return None
        lines = html_lines(job.get("ExternalDescriptionStr") or job.get("ShortDescriptionStr") or "")
        education = html_lines(job.get("ExternalQualificationsStr") or "")
        lines += html_lines(job.get("ExternalResponsibilitiesStr") or "")
        if job.get("ExternalPostedEndDate"):
            lines.append(f"Valid through: {job['ExternalPostedEndDate']}")
        locations = [job["PrimaryLocation"]] if job.get("PrimaryLocation") else []
        for place in (job.get("workLocation") or []) + (job.get("otherWorkLocations") or []):
            country = "Canada" if place.get("Country") == "CA" else place.get("Country")
            label = ", ".join(filter(None, (place.get("TownOrCity"), place.get("Region1") or place.get("Region3"), country)))
            if label:
                locations.append(label)
        for place in job.get("secondaryLocations") or []:
            if place.get("Name"):
                locations.append(place["Name"])
        url = f"{self.board}/job/{identifier}"
        workplace = "remote" if fold(job.get("WorkplaceType") or "") == "remote" else None
        divisions = [job[field] for field in ("Department", "Organization") if job.get(field)]
        return Posting(compact(job["Title"]), employment(job), url, f"{url}/apply/email", list(dict.fromkeys(locations)),
                       job.get("PrimaryLocationCountry"), workplace, divisions, lines + education,
                       qualifications(lines) + education, None, company=job.get("LegalEmployer"))

    def verify(self, identifier, posting_url, application_url):
        url = f"{self.board}/job/{identifier}"
        try:
            if posting_url != url or application_url != f"{url}/apply/email":
                raise CheckError("Oracle destinations do not identify the requisition")
            posting = self.client.get(url, self.job_hosts)
            apply_entry = self.client.get(application_url, self.job_hosts)
            job = self._detail(identifier)
            if not job:
                # Oracle serves a generic application shell even for removed requisitions.
                # The refresh also requires a complete scan and a separate detail check.
                if identifier not in self.listed and posting.status == 200 and apply_entry.status == 200:
                    return (Destination("missing", "Oracle requisition is absent from both public feeds"),
                            Destination("gone", "Oracle no longer exposes a requisition for this application"))
                raise CheckError("Oracle requisition is absent from the public detail feed")
            for response, destination in ((posting, url), (apply_entry, application_url)):
                if (response.status != 200 or response.url != destination
                        or not BeautifulSoup(response.body, "html.parser").select_one('script[src*="oj-hcm-ce"]')):
                    raise CheckError("Oracle posting or application entry could not be verified")
            return Destination("open", url=url), Destination("open", url=application_url)
        except CheckError as exc:
            pending = Destination("pending", str(exc))
            return pending, pending

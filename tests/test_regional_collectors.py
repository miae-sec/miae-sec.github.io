"""Regression fixtures for source formats used by the regional expansion."""

import json
from urllib.parse import parse_qs, urlsplit

import pytest

from internship_tracker.bamboohr import BambooHR
from internship_tracker.eligibility import assess
from internship_tracker.http import CheckError, Response
from internship_tracker.jazzhr import JazzHR
from internship_tracker.oracle import OracleCandidateExperience


def json_reply(url, data):
    return Response(url, 200, json.dumps(data).encode())


def test_bamboohr_validates_complete_inventory_and_requisition_form():
    board = "https://fixture.bamboohr.com/careers"
    job_url = board + "/72"
    row = {
        "id": "72",
        "jobOpeningName": "Aerospace Engineering Intern",
        "jobOpeningShareUrl": job_url,
        "jobOpeningStatus": "Open",
        "location": {"city": "Yellowknife", "state": "Northwest Territories", "addressCountry": "Canada"},
        "description": "<p>Work term: Fall 2027.</p>",
        "employmentStatusLabel": "Internship",
    }

    class Client:
        total = 1
        fields = {"email": {}}

        def get(self, url, hosts):
            if url == board + "/list":
                return json_reply(url, {"meta": {"totalCount": self.total}, "result": [row]})
            if url == job_url + "/detail":
                return json_reply(url, {"result": {"jobOpening": row, "formFields": self.fields}})
            assert url == job_url
            return Response(url, 200, b'<script id="poData" type="application/json">{}</script>')

    client = Client()
    tracker = BambooHR({"id": "fixture", "board": board}, client)
    assert [vacancy.requisition_id for vacancy in tracker.discover()] == ["72"]
    job = tracker.detail("72")
    assert job.locations == ["Yellowknife, Northwest Territories, Canada"]
    assert all(check.status == "open" for check in tracker.verify("72", job_url, job_url))
    client.fields = {}
    assert all(check.status == "pending" for check in tracker.verify("72", job_url, job_url))
    row["jobOpeningStatus"] = "Closed"
    assert all(check.status == "closed" for check in tracker.verify("72", job_url, job_url))
    client.total = 2
    with pytest.raises(CheckError, match="incomplete"):
        list(tracker.discover())


def test_jazzhr_verifies_the_posting_form_and_aerospace_group():
    board = "https://fixture.applytojob.com/apply/"
    job_url = board + "Ab9/Test"
    job = {
        "@type": "JobPosting", "url": job_url, "title": "Engineering Co-op",
        "employmentType": "INTERN",
        "hiringOrganization": {"name": "Fixture Aerospace"},
        "jobLocation": {"address": {"addressLocality": "Moncton", "addressRegion": "NB"}},
    }

    class Client:
        form_id = "Ab9"

        def get(self, url, hosts):
            if url == board:
                return Response(url, 200, f'''
                    <div class="job-board-list"><div class="jobs-list"><ul>
                    <li class="list-group-item"><h3><a href="{job_url}">Engineering Co-op</a></h3>
                    <p><i class="fa-map-marker"></i>Moncton, NB</p></li>
                    </ul></div></div>'''.encode())
            assert url == job_url
            return Response(url, 200, f'''
                <script type="application/ld+json">{json.dumps(job)}</script>
                <div id="job-description">
                  <p>The employer is hiring within its Aerospace Component Manufacturing Group.</p>
                </div>
                <form id="form_submit_new_resume" action="{job_url}">
                  <input name="resumator-job-value" value="{self.form_id}">
                </form>'''.encode())

    client = Client()
    source = {"id": "fixture", "board": board, "aerospace_divisions": {
        "Aerospace Component Manufacturing Group": "https://fixture.example/aerospace",
    }}
    tracker = JazzHR(source, client)
    assert [vacancy.requisition_id for vacancy in tracker.discover()] == ["Ab9"]
    role = tracker.detail("Ab9")
    assert role.divisions == ["Aerospace Component Manufacturing Group"]
    assert role.locations == ["Moncton, NB"]
    assert assess(role, source)["company"] == "Fixture Aerospace"
    assert all(check.status == "open" for check in tracker.verify("Ab9", job_url, job_url))
    client.form_id = "Other"
    posted, applied = tracker.verify("Ab9", job_url, job_url)
    assert posted.status == "open" and applied.status == "pending"


def test_oracle_paginates_and_checks_requisition_specific_application():
    board = "https://fixture.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_A"
    job_url = board + "/job/26"
    apply_url = job_url + "/apply/email"
    jobs = [{"Id": str(number), "Title": "Engineering Co-op", "PrimaryLocation": "Winnipeg, MB, Canada"}
            for number in range(1, 27)]
    detail = {**jobs[-1], "PrimaryLocationCountry": "CA", "ExternalDescriptionStr": "<p>Work term: Summer 2027.</p>",
              "SecondaryLocation": "Summerside", "secondaryLocations": [{"Name": "Summerside, PE, Canada"}]}

    class Client:
        bad_second_page = False
        application_error = False
        detail_missing = False

        def get(self, url, hosts):
            if url in {job_url, apply_url}:
                if url == apply_url and self.application_error:
                    return Response(url, 503, b"")
                return Response(url, 200, b'<script src="https://static.oracle.com/js/oj-hcm-ce/loader.js"></script>')
            uri = urlsplit(url)
            if uri.path.endswith("recruitingCEJobRequisitionDetails"):
                return json_reply(url, {"items": [] if self.detail_missing else [detail]})
            assert uri.path.endswith("recruitingCEJobRequisitions")
            finder = parse_qs(uri.query)["finder"][0]
            offset = int(finder.rsplit("offset=", 1)[1])
            rows = jobs[offset:offset + 25]
            if offset and self.bad_second_page:
                rows = jobs[:1]
            return json_reply(url, {"items": [{
                "Offset": offset, "Limit": 25, "SiteNumber": "CX_A", "TotalJobsCount": len(jobs), "requisitionList": rows,
            }]})

    client = Client()
    tracker = OracleCandidateExperience({"id": "fixture", "board": board}, client)
    assert [vacancy.requisition_id for vacancy in tracker.discover()] == [str(number) for number in range(1, 27)]
    posting = tracker.detail("26")
    assert posting.locations == ["Winnipeg, MB, Canada", "Summerside, PE, Canada"]
    assert posting.apply_url == apply_url
    posted, applied = tracker.verify("26", job_url, apply_url)
    assert posted.status == applied.status == "open"
    assert applied.url == apply_url
    client.application_error = True
    assert tracker.verify("26", job_url, apply_url)[1].status == "pending"
    client.bad_second_page = True
    with pytest.raises(CheckError, match="pagination"):
        list(tracker.discover())
    client.bad_second_page = client.application_error = False
    assert list(tracker.discover())[-1].requisition_id == "26"
    # An empty detail result for a requisition still listed is inconclusive.
    client.detail_missing = True
    assert tracker.verify("26", job_url, apply_url)[1].status == "pending"
    jobs.pop()
    assert len(list(tracker.discover())) == 25
    assert tracker.verify("26", job_url, apply_url)[1].status == "gone"

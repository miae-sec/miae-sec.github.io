import json

import pytest

from internship_tracker.eligibility import canadian_location, compensation
from internship_tracker.http import Response
from internship_tracker.refresh import refresh, setup

from test_internship_tracker import FIRST, SECOND, FixtureBoard, key, role, workspace

GREENHOUSE = "https://job-boards.greenhouse.io/global-aero"
GREENHOUSE_API = "https://boards-api.greenhouse.io/v1/boards/global-aero/jobs"
GLOBAL_SOURCE = {
    "id": "global-aero",
    "name": "International Aerospace Fixture",
    "collector": "greenhouse",
    "enabled": True,
    "board": GREENHOUSE,
    "aerospace_evidence_url": "https://aerospace.example/international",
}


@pytest.mark.parametrize("label,region", [
    ("Vancouver, Colombie-Britannique", "BC"), ("Edmonton, AB", "AB"),
    ("Saskatoon, Saskatchewan", "SK"), ("Winnipeg, MB", "MB"),
    ("Toronto, CAN", "ON"), ("Montréal (Québec)", "QC"),
    ("Moncton, Nouveau-Brunswick", "NB"), ("Halifax, Nova Scotia, CA, B3J 1A1", "NS"),
    ("Charlottetown, Île-du-Prince-Édouard", "PE"), ("St. John's, Terre-Neuve-et-Labrador", "NL"),
    ("Whitehorse, Yukon", "YT"), ("Yellowknife, Territoires du Nord-Ouest", "NT"),
    ("Iqaluit, NU", "NU"),
])
def test_canadian_provinces_and_territories(label, region):
    geography = canadian_location([label], None, None, [])
    assert geography.regions == (region,)
    assert geography.locations and not geography.review_reason


@pytest.mark.parametrize("label", [[], ["CA"], ["Long Beach, CA"], ["Los Angeles, California, United States"]])
def test_no_inferred_canada_from_missing_or_ambiguous_ca(label):
    assert not canadian_location(label, "CA", None, []).locations


def test_dual_country_multiple_regions_and_canadian_remote():
    geography = canadian_location(
        ["Long Beach, CA / Toronto, CAN", "Edmonton, AB; Toronto, Ontario", "Remote – Canada"],
        None, None, [],
    )
    assert geography.locations == ("Toronto, ON", "Edmonton, AB", "Remote – Canada")
    assert geography.regions == ("ON", "AB", "Remote – Canada")
    assert canadian_location(["Remote"], None, None, ["Télétravail partout au Canada"]).regions == ("Remote – Canada",)
    assert canadian_location(["Remote"], None, None, ["Applicants must be based in Canada."]).locations == ("Remote – Canada",)
    assert canadian_location(["Remote"], None, None, ["We cannot support remote work from Canada."]).review_reason
    assert not canadian_location(["Remote – United States"], None, None, []).review_reason


class GreenhouseFixture:
    def __init__(self, posts):
        self.posts = {item["id"]: item for item in posts}
        self.requests = []
        self.forms = {}

    def get(self, url, hosts):
        self.requests.append(url)
        if url == GREENHOUSE_API + "?content=true":
            body = {"jobs": list(self.posts.values()), "meta": {"total": len(self.posts)}}
            return Response(url, 200, json.dumps(body).encode())
        identifier = int(url.split("?")[0].rsplit("/", 1)[1])
        if url.startswith(GREENHOUSE_API):
            body = {**self.posts[identifier], "questions": []}
            return Response(url, 200, json.dumps(body).encode())
        html = self.forms.get(identifier, "<h1 class='section-header'>Intern</h1>"
                                          "<form id='application-form'><input type='email'></form>")
        return Response(url, 200, html.encode())


def greenhouse_post(identifier, location, content):
    return {
        "id": identifier, "title": f"Electrical Engineering Intern {identifier} (Fall 2027)",
        "location": {"name": location}, "content": content,
        "absolute_url": f"{GREENHOUSE}/jobs/{identifier}",
    }


def test_international_board_only_publishes_canadian_placements_and_revalidates(workspace):
    (workspace / "internship_data/sources.json").write_text(json.dumps([GLOBAL_SOURCE]))
    setup(workspace)
    client = GreenhouseFixture([
        greenhouse_post(1, "Toronto, CAN", "<p>This role is a student placement.</p>"),
        greenhouse_post(2, "Long Beach, CA", "<p>Compensation: $25 USD per hour.</p>"),
        greenhouse_post(3, "Remote", "<p>This is a paid internship.</p>"),
        greenhouse_post(4, "Edmonton, AB / Toronto, CAN; Long Beach, CA", "<p>This internship is unpaid.</p>"),
    ])
    state = refresh(workspace, client, FIRST)
    assert set(state["listings"]) == {"global-aero:1"}
    assert set(json.loads((workspace / "internship_data/review.json").read_bytes())) == {"global-aero:3"}
    row = state["listings"]["global-aero:1"]
    assert row["paid_status"] == "unknown" and row["pay_evidence"] is None
    assert row["pay"] == "Not disclosed" and row["location"] == "Toronto, ON"
    counts = state["summary"]["counts"]
    assert counts["location_excluded"] == counts["pay_unknown"] == counts["unpaid"] == counts["geography_review"] == 1
    assert state["summary"]["published_by_region"] == {"ON": 1}
    assert state["summary"]["employers_checked"] == ["global-aero"]
    assert "Includes internships with confirmed pay or undisclosed compensation. Explicitly unpaid roles are excluded." in (
        workspace / "README.md"
    ).read_text()
    client.forms[1] = "<p>This role is no longer available.</p>"
    previous_calls = client.requests.count(f"{GREENHOUSE}/jobs/1")
    second = refresh(workspace, client, SECOND)
    assert not second["listings"]
    assert second["summary"]["employers_with_no_qualifying_openings"] == ["global-aero"]
    assert "closed" in second["archive"][0]["removal_reason"]
    assert client.requests.count(f"{GREENHOUSE}/jobs/1") == previous_calls + 1


def test_previously_withheld_pay_unknown_is_revalidated_and_published(workspace, role):
    setup(workspace)
    board = FixtureBoard()
    role["additionalPlain"] = "No mention of compensation."
    board.add(role)
    state = refresh(workspace, board, FIRST)
    record = state["listings"].pop(key(role))
    record["pay"] = None
    record.pop("review_reason")
    (workspace / "internship_data/listings.json").write_text(json.dumps(state))
    (workspace / "internship_data/review.json").write_text(json.dumps({key(role): record}))
    board.requests.clear()
    result = refresh(workspace, board, SECOND)
    migrated = result["listings"][key(role)]
    assert migrated["first_seen"] == FIRST.isoformat()
    assert migrated["last_verified"] == SECOND.isoformat()
    assert migrated["pay"] == "Not disclosed"
    assert role["applyUrl"] in board.requests
    assert json.loads((workspace / "internship_data/review.json").read_bytes()) == {}


@pytest.mark.parametrize("lines,value", [
    (["Pay rate: CAD $60,008"], "CAD $60,008"),
    (["Base Pay Range (Ontario Only)", "$60,008 — $60,008 USD"], "$60,008 — $60,008 USD"),
    (["Annual salary range", "$32,000 to $35,000 CAD"], "$32,000 to $35,000 CAD / year"),
])
def test_compensation_retains_currency_and_detects_separate_official_pay_heading(lines, value):
    assert compensation(lines, None)[:2] == ("paid", value)


def test_hosted_rippling_walks_all_pages_and_checks_live_application():
    from uuid import UUID

    from internship_tracker.rippling import RipplingHosted

    board = "https://ats.rippling.com/aero/jobs"
    ids = [str(UUID(int=n)) for n in range(1, 22)]
    rows = [
        {"id": key, "name": "Engineering Intern", "url": f"{board}/{key}"}
        for key in ids
    ]

    class HostedFixture:
        def get(self, url, hosts):
            if "/jobs?" in url:
                page = 0 if "page=0" in url else 1
                values = {"items": rows[page * 20:(page + 1) * 20], "page": page, "pageSize": 20, "totalItems": 21}
                props = {"dehydratedState": {"queries": [{
                    "queryKey": ["board", "aero", "job-posts"], "state": {"data": values},
                }]}}
            else:
                props = {"apiData": {"jobPost": {
                    "uuid": ids[-1], "name": "Engineering Intern",
                    "description": {"role": "<p>This is a paid internship.</p>"},
                    "workLocations": ["Edmonton, AB"], "activeJobApplication": {"basicQuestions": [{}]},
                }}}
            embed = {"query": {"jobBoardSlug": "aero"}, "props": {"pageProps": props}}
            page = f'<h1>Engineering Intern</h1><button>Apply now</button><script id="__NEXT_DATA__">{json.dumps(embed)}</script>'
            return Response(url, 200, page.encode())

    collector = RipplingHosted({"id": "aero", "board": board}, HostedFixture())
    assert [role.requisition_id for role in collector.discover()] == ids
    job = collector.detail(ids[-1])
    assert job.locations == ["Edmonton, AB"]
    assert all(result.status == "open" for result in collector.verify(ids[-1], job.posting_url, job.apply_url))

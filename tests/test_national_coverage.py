import json
from pathlib import Path

import pytest

from internship_tracker.eligibility import PROVINCES, canadian_location, compensation
from internship_tracker.http import Response
from internship_tracker.refresh import refresh, setup, source_registry, summarize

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


@pytest.mark.parametrize("region,city,english,french", [
    ("AB", "Edmonton", "Alberta", "Alberta"),
    ("BC", "Vancouver", "British Columbia", "Colombie-Britannique"),
    ("MB", "Winnipeg", "Manitoba", "Manitoba"),
    ("NB", "Moncton", "New Brunswick", "Nouveau-Brunswick"),
    ("NL", "St. John's", "Newfoundland and Labrador", "Terre-Neuve-et-Labrador"),
    ("NS", "Halifax", "Nova Scotia", "Nouvelle-Écosse"),
    ("NT", "Yellowknife", "Northwest Territories", "Territoires du Nord-Ouest"),
    ("NU", "Iqaluit", "Nunavut", "Nunavut"),
    ("ON", "Toronto", "Ontario", "Ontario"),
    ("PE", "Charlottetown", "Prince Edward Island", "Île-du-Prince-Édouard"),
    ("QC", "Montréal", "Quebec", "Québec"),
    ("SK", "Saskatoon", "Saskatchewan", "Saskatchewan"),
    ("YT", "Whitehorse", "Yukon Territory", "Territoire du Yukon"),
])
def test_canadian_provinces_and_territories(region, city, english, french):
    for label in (f"{city}, {region}", f"{city}, {english}, Canada", f"{city} ({french}), Canada",
                  f"{english}, Canada", f"Canada – {region}"):
        geography = canadian_location([label], None, None, [])
        assert geography.regions == (region,), label
        assert geography.locations and not geography.review_reason
    assert canadian_location([region], "CA", None, []).locations == (region,)


@pytest.mark.parametrize("label,expected", [
    ("Halifax, Nova Scotia, CA, B3J 1A1", "Halifax, Nova Scotia"),
    ("Yellowknife, T. N.-O.", "Yellowknife, T. N.-O."),
    ("Vancouver, C.-B.", "Vancouver, C.-B."),
    ("St. John's NL", "St. John's, NL"),
    ("Halifax, N.-É.", "Halifax, N.-É."),
    ("Toronto, CAN", "Toronto, ON"),
    ("Saskatoon – SK", "Saskatoon, SK"),
])
def test_location_punctuation_and_french_abbreviations(label, expected):
    assert canadian_location([label], None, None, []).locations == (expected,)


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
    assert canadian_location(["Remote – United States (Canada excluded)"], None, None, []).locations == ()
    assert canadian_location(["Canada"], "CA", "remote", []).locations == ("Remote – Canada",)
    assert canadian_location(["Remote – United States and Canada"], None, None, []).locations == ("Remote – Canada",)
    assert canadian_location(["Remote (US or Canada)"], None, None, []).locations == ("Remote – Canada",)
    assert canadian_location(["Télétravail (Québec)"], None, None, []).locations == ("Remote – QC",)
    assert canadian_location(["Remote"], None, None, [
        "The internship may be performed remotely from Canada, no relocation required.",
    ]).locations == ("Remote – Canada",)
    assert canadian_location(["Toronto, ON and Halifax, NS, Winnipeg, MB"], None, None, []).regions == ("ON", "NS", "MB")
    assert canadian_location(["Omaha, NE"], "US", None, []).outside_canada


def test_enabled_employer_registry_covers_provinces_and_records_northern_gaps():
    data = Path(__file__).parents[1] / "internship_data"
    sources = source_registry(data)
    enabled_regions = {region for source in sources.values() if source["enabled"]
                       for region in source.get("coverage_regions", [])}
    documented_gaps = {region for source in sources.values() if not source["enabled"] and source.get("reason")
                       for region in source.get("coverage_regions", [])}
    assert PROVINCES.keys() - {"NU"} <= enabled_regions
    assert PROVINCES.keys() <= enabled_regions | documented_gaps


def test_summary_distinguishes_a_failed_source_from_an_unmonitored_region():
    sources = {
        "ok": {"enabled": True, "coverage_regions": ["MB"]},
        "bad": {"enabled": True, "coverage_regions": ["MB", "NU"]},
        "disabled": {"enabled": False, "coverage_regions": ["PE"]},
    }
    state = {"listings": {}, "sources": {
        "ok": {"issues": [], "counts": {"verified_open": 0}},
        "bad": {"issues": ["HTTP 503"], "counts": {}},
    }}
    report = summarize(state, sources, {})
    assert report["source_coverage_by_region"]["MB"] == {
        "enabled": ["bad", "ok"], "checked": ["ok"], "failed": ["bad"],
    }
    assert report["source_coverage_by_region"]["NU"] == {"enabled": ["bad"], "checked": [], "failed": ["bad"]}
    assert report["source_coverage_by_region"]["PE"] == {"enabled": [], "checked": [], "failed": []}
    assert report["employers_with_no_qualifying_openings"] == ["ok"]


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


def test_full_posting_can_confirm_canadian_remote_for_role_with_a_foreign_board_location(workspace):
    (workspace / "internship_data/sources.json").write_text(json.dumps([GLOBAL_SOURCE]))
    setup(workspace)
    listing = greenhouse_post(8, "Long Beach, CA", "<p>Electrical Engineering internship.</p>")

    class RemoteDetail(GreenhouseFixture):
        def get(self, url, hosts):
            response = super().get(url, hosts)
            if url.startswith(f"{GREENHOUSE_API}/8"):
                body = json.loads(response.body)
                body["content"] = "<p>This internship may be performed remotely from Canada.</p>"
                return Response(url, 200, json.dumps(body).encode())
            return response

    state = refresh(workspace, RemoteDetail([listing]), FIRST)
    assert state["listings"]["global-aero:8"]["location"] == "Remote – Canada"
    assert state["summary"]["published_by_region"] == {"Remote – Canada": 1}


def test_multi_location_role_publishes_once_and_counts_each_canadian_region(workspace):
    (workspace / "internship_data/sources.json").write_text(json.dumps([GLOBAL_SOURCE]))
    setup(workspace)
    locations = "Winnipeg, MB; Iqaluit, NU; Montréal, Québec; Long Beach, CA; Remote (US or Canada)"
    role = greenhouse_post(9, locations, "<p>This is a paid internship.</p>")
    state = refresh(workspace, GreenhouseFixture([role]), FIRST)
    assert list(state["listings"]) == ["global-aero:9"]
    assert state["listings"]["global-aero:9"]["location"] == "Winnipeg, MB; Iqaluit, NU; Montréal, Québec; Remote – Canada"
    assert state["summary"]["published_by_region"] == {"MB": 1, "NU": 1, "QC": 1, "Remote – Canada": 1}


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

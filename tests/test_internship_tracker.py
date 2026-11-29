import copy
import json
from datetime import date
from pathlib import Path
from uuid import UUID

import pytest

from internship_tracker import lever
from internship_tracker.eligibility import assess
from internship_tracker.http import CheckError, Response
from internship_tracker.lever import posting
from internship_tracker.readme import END, HEADING, START, marker_bounds
from internship_tracker.refresh import refresh, setup

FIXTURES = Path(__file__).parent / "fixtures"
BOARD = "https://jobs.lever.co/test-aerospace"
API = "https://api.lever.co/v0/postings/test-aerospace"
SOURCE = {
    "id": "test-aerospace",
    "name": "Fixture Aerospace",
    "careers_url": "https://aerospace.example/careers",
    "enabled": True,
    "collector": "lever",
    "board": BOARD,
    "aerospace_evidence_url": "https://aerospace.example/aerospace",
}
FIRST = date(2027, 4, 12)
SECOND = date(2027, 4, 19)
ORIGINAL = b"# Website\r\n\r\nExisting caf\xc3\xa9.  \r\n\r\n## Existing setup\r\n\r\n`jekyll serve`\r\n"
APPLICATION = (FIXTURES / "lever-application.html").read_bytes()
POSTING = (FIXTURES / "lever-posting.html").read_bytes()


class FixtureBoard:
    def __init__(self):
        self.pages = {0: []}
        self.detail = {}
        self.web = {}
        self.requests = []

    def add(self, role, discover=True):
        self.detail[role["id"]] = role
        self.web[role["hostedUrl"]] = POSTING.replace(
            b"bf22f26b-ae72-425b-83eb-6df6982dafa8", role["id"].encode()
        )
        self.web[role["applyUrl"]] = APPLICATION
        if discover:
            self.pages[0].append(role)

    def get(self, url, hosts):
        self.requests.append(url)
        if url.startswith(f"{API}/"):
            identifier = url.removeprefix(f"{API}/").split("?")[0]
            reply = self.detail.get(identifier, 404)
        elif url.startswith(API):
            skip = int(url.rsplit("skip=", 1)[1])
            reply = self.pages[skip]
        else:
            reply = self.web.get(url, 404)
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, int):
            return Response(url, reply, b"")
        if isinstance(reply, Response):
            return reply
        return Response(url, 200, reply if isinstance(reply, bytes) else json.dumps(reply).encode())


@pytest.fixture
def workspace(tmp_path):
    data = tmp_path / "internship_data"
    data.mkdir()
    (data / "sources.json").write_text(json.dumps([SOURCE]))
    (tmp_path / "README.md").write_bytes(ORIGINAL)
    (tmp_path / "style.css").write_bytes((Path(__file__).parents[1] / "style.css").read_bytes())
    return tmp_path


@pytest.fixture
def role():
    return json.loads((FIXTURES / "lever-posting.json").read_bytes())


def variant(role, number, **changes):
    item = {**copy.deepcopy(role), **changes}
    item["id"] = str(UUID(int=number))
    item["hostedUrl"] = f"{BOARD}/{item['id']}"
    item["applyUrl"] = f"{item['hostedUrl']}/apply"
    return item


def key(role):
    return f"{SOURCE['id']}:{role['id']}"


def test_weekly_transition_preserves_readme_and_handles_new_closed_and_pending_roles(workspace, role, monkeypatch):
    monkeypatch.setattr(lever, "PAGE_SIZE", 3)
    board = FixtureBoard()
    kept = variant(role, 2, text="Stage en avionique (Automne 2027)")
    pending = variant(role, 3, text="Stage en aéronautique (Automne 2027)")
    added = variant(role, 4, text="Stage en génie mécanique (Automne 2027)")
    board.add(role)
    board.add(kept)
    board.add(pending)
    board.pages[3] = []
    readme = workspace / "README.md"
    setup(workspace)
    initial = readme.read_bytes()
    assert initial[:len(ORIGINAL)] == ORIGINAL
    assert initial.startswith(ORIGINAL + b"\r\n" + HEADING + b"\r\n")
    assert initial.rstrip().endswith(END)
    setup(workspace)
    assert readme.read_bytes() == initial

    state = refresh(workspace, board, FIRST)
    assert set(state["listings"]) == {key(role), key(kept), key(pending)}
    assert state["last_successful_refresh"] == FIRST.isoformat()
    first = readme.read_bytes()

    data = workspace / "internship_data" / "listings.json"
    previous = json.loads(data.read_bytes())
    previous["presentation"] = {"listing_order": list(previous["listings"])}
    for record in previous["listings"].values():
        record["location_filters"] = {"region:QC": {"label": "Québec"}}
    data.write_text(json.dumps(previous))

    board.add(added, discover=False)
    pool = variant(role, 5, text="Internship Talent Pool")
    board.pages = {0: [kept, kept, pool], 3: [added]}
    board.web[role["applyUrl"]] = "<main>Cette offre n’est plus disponible.</main>".encode()
    board.web[pending["applyUrl"]] = 503
    board.requests.clear()
    state = refresh(workspace, board, SECOND)
    second = readme.read_bytes()

    assert second[:len(ORIGINAL)] == ORIGINAL
    for token in (HEADING, START, END):
        assert second.count(token) == 1
    assert second.rstrip().endswith(END)
    assert (first[:marker_bounds(first)[0]], first[marker_bounds(first)[1]:]) == (
        second[:marker_bounds(second)[0]], second[marker_bounds(second)[1]:],
    )
    assert role["text"].encode() not in second
    assert [line for line in first.splitlines() if kept["text"].encode() in line] == [
        line for line in second.splitlines() if kept["text"].encode() in line
    ]
    assert kept["text"].encode() in second
    assert set(state["listings"]) == {key(kept), key(pending), key(added)}
    assert json.loads(data.read_bytes()) == state
    assert "presentation" not in state
    assert all("location_filters" not in record for record in (*state["listings"].values(), *state["archive"]))
    assert state["archive"][0]["removed_on"] == SECOND.isoformat()
    assert "closed" in state["archive"][0]["removal_reason"]
    assert set(board.requests) >= {
        item[field] for item in (role, kept, pending, added) for field in ("hostedUrl", "applyUrl")
    }
    assert any("skip=3" in url for url in board.requests)
    assert state["listings"][key(added)]["first_seen"] == SECOND.isoformat()
    assert second.index(added["applyUrl"].encode()) < second.index(kept["applyUrl"].encode())
    assert state["listings"][key(pending)]["last_verified"] == FIRST.isoformat()
    assert state["listings"][key(pending)]["pending_recheck"]
    assert f"]({pending['applyUrl']}) †".encode() in second
    assert state["last_successful_refresh"] == FIRST.isoformat()
    assert state["last_attempt"] == SECOND.isoformat()
    assert state["summary"]["sources_failed"] == [SOURCE["id"]]
    assert b"1 failed or incomplete" in second


def test_french_paid_placement_fields_and_multiple_disciplines(role):
    record = assess(posting(role), SOURCE)
    assert record["location"] == "Montréal, Québec"
    assert record["pay"] == "25,50 $ à 32,00 $ CAD par heure"
    assert record["work_term"] == "Fall 2027"
    assert record["duration"] == "8–12 mois"
    assert record["extension_possible"] == "Yes"
    assert record["security_clearance"] == "Vous devez être admissible à obtenir une cote de sécurité Secret."
    assert set(record["disciplines"]) == {
        "Mechanical Engineering", "Electrical Engineering", "Aerospace Engineering", "Mathematics", "Physics",
    }
    assert record["undergraduate_required"] == "Yes"
    assert record["return_to_school"] == "Yes"
    assert record["minimum_semesters"] == 2


def test_paid_tbd_unknown_unpaid_and_overseas(workspace, role):
    setup(workspace)
    board = FixtureBoard()
    paid = variant(role, 1, text="Finance Intern (Spring/Summer 2027)", additionalPlain="This is a paid internship.")
    unknown = variant(role, 2, text="Co-op Analyst (Automne 2027)", additionalPlain="Paid time off is available.")
    unpaid = variant(role, 3, additionalPlain="This is an unpaid internship.")
    abroad = variant(
        role, 4, text="Intern (Winter 2027)", additionalPlain="Paid internship.", country="US",
        categories={"location": "Wichita, KS, USA", "commitment": "Internship"},
    )
    pool = variant(role, 5, text="Internship Talent Pool")
    for item in (paid, unknown, unpaid, abroad, pool):
        board.add(item)
    result = refresh(workspace, board, FIRST)
    assert set(result["listings"]) == {key(paid), key(unknown)}
    assert result["listings"][key(paid)]["pay"] == "Paid – amount TBD"
    assert result["listings"][key(paid)]["work_term"] == "Spring/Summer 2027"
    assert result["listings"][key(paid)]["pay_evidence"]["text"] == "This is a paid internship."
    review = json.loads((workspace / "internship_data" / "review.json").read_bytes())
    assert review == {}
    assert result["listings"][key(unknown)]["pay"] == "Not disclosed"
    assert result["listings"][key(unknown)]["paid_status"] == "unknown"
    assert result["listings"][key(unknown)]["pay_evidence"] is None
    assert result["summary"]["compensation_not_disclosed"] == [key(unknown)]
    assert unknown["text"] in (workspace / "README.md").read_text()


def test_pagination_deduplicates_bilingual_requisitions_and_sorts_new_first(workspace, role, monkeypatch):
    monkeypatch.setattr(lever, "PAGE_SIZE", 2)
    setup(workspace)
    earlier = variant(role, 10, text="Stage, logiciels (Automne 2027)")
    later = variant(role, 11, text=earlier["text"])
    duplicate = {**earlier, "text": "Software internship (Fall 2027)"}
    board = FixtureBoard()
    board.add(earlier)
    refresh(workspace, board, FIRST)
    board.add(later, discover=False)
    board.pages = {0: [earlier, duplicate], 2: [later]}
    result = refresh(workspace, board, SECOND)
    assert set(result["listings"]) == {key(earlier), key(later)}
    assert result["listings"][key(earlier)]["title"] == earlier["text"]
    assert any("skip=2" in url for url in board.requests)
    readme = (workspace / "README.md").read_text()
    assert readme.index(later["hostedUrl"]) < readme.index(earlier["hostedUrl"])


def test_past_deadline_expires_without_expiring_on_deadline(workspace, role):
    setup(workspace)
    role["additionalPlain"] = "Stage rémunéré.\nDate limite de candidature : le 12 avril 2027."
    board = FixtureBoard()
    board.add(role)
    assert key(role) in refresh(workspace, board, FIRST)["listings"]
    result = refresh(workspace, board, SECOND)
    assert not result["listings"]
    assert result["archive"][0]["removal_reason"] == "Application deadline passed on 2027-04-12"


@pytest.mark.parametrize("bad_application", [404, 410, "redirect"])
def test_broken_application_requires_confirmation_and_archives(workspace, role, bad_application):
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    assert key(role) in refresh(workspace, board, FIRST)["listings"]
    board.requests.clear()
    board.web[role["applyUrl"]] = (
        Response(BOARD, 200, b"<h1>Careers</h1>") if bad_application == "redirect" else bad_application
    )
    result = refresh(workspace, board, SECOND)
    assert not result["listings"]
    reason = result["archive"][0]["removal_reason"]
    if bad_application == "redirect":
        assert "redirected" in reason
    else:
        assert str(bad_application) in reason
        assert board.requests.count(role["applyUrl"]) == 2


def test_same_requisition_replacement_updates_link(workspace, role):
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    refresh(workspace, board, FIRST)
    replacement = {**role, "hostedUrl": role["hostedUrl"] + "?lang=fr", "applyUrl": role["applyUrl"] + "?lang=fr"}
    board.web[role["hostedUrl"]] = Response(BOARD, 200, b"<h1>All jobs</h1>")
    board.web[role["applyUrl"]] = 410
    board.add(replacement, discover=False)
    result = refresh(workspace, board, SECOND)
    assert not result["archive"]
    assert result["listings"][key(role)]["application_url"] == replacement["applyUrl"]
    assert result["listings"][key(role)]["first_seen"] == FIRST.isoformat()
    assert replacement["applyUrl"] in (workspace / "README.md").read_text()


def test_posting_apply_button_can_supply_replacement(workspace, role):
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    moved = role["applyUrl"] + "?lang=fr"
    board.web[role["applyUrl"]] = Response(BOARD, 200, b"<h1>All jobs</h1>")
    board.web[role["hostedUrl"]] = POSTING.replace(b'/apply"', b'/apply?lang=fr"')
    board.web[moved] = APPLICATION
    result = refresh(workspace, board, FIRST)
    assert result["listings"][key(role)]["application_url"] == moved


@pytest.mark.parametrize("failure", [403, 429, 503, CheckError("timeout"), b"<html>Changed markup</html>"])
def test_temporary_application_failure_retains_last_verified(workspace, role, failure):
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    refresh(workspace, board, FIRST)
    board.web[role["applyUrl"]] = failure
    result = refresh(workspace, board, SECOND)
    listing = result["listings"][key(role)]
    assert listing["last_verified"] == FIRST.isoformat()
    assert listing["pending_recheck"]
    assert result["last_successful_refresh"] == FIRST.isoformat()
    assert "Fixture Aerospace" in (workspace / "README.md").read_text()
    assert not result["archive"]


def test_incomplete_pagination_preserves_rows_even_if_old_link_is_missing(workspace, role, monkeypatch):
    monkeypatch.setattr(lever, "PAGE_SIZE", 1)
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    board.pages[1] = []
    refresh(workspace, board, FIRST)
    board.pages[1] = 503
    board.detail.clear()
    board.web[role["applyUrl"]] = 404
    result = refresh(workspace, board, SECOND)
    assert result["listings"][key(role)]["last_verified"] == FIRST.isoformat()
    assert result["listings"][key(role)]["pending_recheck"]
    assert not result["archive"]


def test_absence_from_board_still_checks_individual_requisition(workspace, role):
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    refresh(workspace, board, FIRST)
    board.pages[0] = []
    board.requests.clear()
    result = refresh(workspace, board, SECOND)
    assert result["listings"][key(role)]["last_verified"] == SECOND.isoformat()
    assert f"{API}/{role['id']}?mode=json" in board.requests
    assert role["hostedUrl"] in board.requests and role["applyUrl"] in board.requests


@pytest.mark.parametrize("markers", [b"", END + b"\n" + START, START + b"\n" + START + b"\n" + END, START])
def test_invalid_markers_fail_before_writes_or_network(workspace, markers):
    readme = workspace / "README.md"
    original = ORIGINAL + markers
    readme.write_bytes(original)
    board = FixtureBoard()
    with pytest.raises(ValueError, match="INTERNSHIPS"):
        refresh(workspace, board, FIRST)
    assert not board.requests
    assert readme.read_bytes() == original
    assert not (workspace / "internship_data" / "listings.json").exists()


def test_marked_section_with_existing_content_is_reused(workspace):
    readme = workspace / "README.md"
    readme.write_bytes(ORIGINAL + b"\r\n" + HEADING + b"\r\n\r\nExisting listing notes.")
    setup(workspace)
    after = readme.read_bytes()
    assert after.startswith(ORIGINAL)
    assert after.count(HEADING) == after.count(START) == after.count(END) == 1
    assert b"Existing listing notes." in after
    setup(workspace)
    assert readme.read_bytes() == after


def test_separate_enrollment_returning_standing_and_clearance(role):
    role["descriptionPlain"] = (
        "Currently enrolled in a bachelor's or master's degree in computer science.\n"
        "Second-year standing is required.\n"
        "You are not required to return to school after the internship.\n"
        "Must be eligible for Controlled Goods and pass a background check."
    )
    role["lists"] = []
    result = assess(posting(role), SOURCE)
    assert result["undergraduate_required"] == "No"
    assert result["return_to_school"] == "No"
    assert result["minimum_semesters"] is None
    assert result["academic_standing"] == "Second-year standing is required."
    assert result["security_clearance"] is None


def test_diversified_employer_scope_and_official_pay_policy(role):
    role["additionalPlain"] = "We offer mentoring and experience."
    source = {
        key: value for key, value in SOURCE.items() if key != "aerospace_evidence_url"
    }
    source["aerospace_divisions"] = {"Systèmes spatiaux": "https://aerospace.example/space"}
    source["paid_policies"] = [{
        "commitments": ["Stage"],
        "divisions": ["Systèmes spatiaux"],
        "url": "https://aerospace.example/space/intern-pay",
        "evidence": "All student placements in the Canadian space division are paid.",
    }]
    assert assess(posting(role), source)["pay"] == "Paid – amount TBD"
    assert assess(posting(role), source)["pay_evidence"]["url"] == source["paid_policies"][0]["url"]
    role["categories"]["department"] = "Unrelated finance services"
    assert assess(posting(role), source) is None


def test_structured_vacancy_with_explicit_placement_description(workspace, role):
    setup(workspace)
    board = FixtureBoard()
    role["text"] = "Avionics placement"
    role["descriptionPlain"] = "This role is a paid student placement.\nStart date: September 2027."
    role["additionalPlain"] = "$24 to $29 CAD per hour"
    role["categories"] = {"location": "Remote, Canada", "commitment": "Full Time"}
    board.add(role)
    result = refresh(workspace, board, FIRST)["listings"][key(role)]
    assert result["location"] == "Remote – Canada"
    assert result["pay"] == "$24 to $29 CAD per hour"
    assert result["work_term"] == "Fall 2027"


def test_generic_program_page_and_english_technical_use_of_stage_do_not_qualify(role):
    role["categories"]["commitment"] = "Full Time"
    for title in ("Internship Program", "First Stage Propulsion Engineer"):
        role["text"] = title
        assert assess(posting(role), SOURCE) is None

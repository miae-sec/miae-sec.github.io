import json

import pytest

from internship_tracker.disciplines import education_programs
from internship_tracker.eligibility import assess, work_term
from internship_tracker.http import Response
from internship_tracker.lever import posting
from internship_tracker.publication import BADGE_DIR
from internship_tracker.refresh import refresh, setup

from test_internship_tracker import FIRST, FIXTURES, SECOND, SOURCE, FixtureBoard, key, role, workspace

FIELDS = ["title", "company", "location", "work_term", "disciplines"]


def test_rippling_full_title_supplies_discipline_without_a_discipline_field(workspace):
    board_url = "https://example.rippling-ats.com/"
    posting_url = board_url + "job/42/data-science-intern"
    source = {
        **SOURCE, "id": "example-imaging", "name": "Example Imaging Careers",
        "collector": "rippling", "board": board_url,
    }
    (workspace / "internship_data/sources.json").write_text(json.dumps([source]))

    class RipplingFixture:
        def get(self, url, hosts):
            if url == board_url:
                html = (
                    b'<h1>Career Opportunities</h1><a class="mobile-apply-link"'
                    b' href="/job/42/data-science-intern">Research Intern</a>'
                )
            else:
                assert url == posting_url
                html = (FIXTURES / "wyvern-style-posting.html").read_bytes()
            return Response(url, 200, html)

    setup(workspace)
    result = refresh(workspace, RipplingFixture(), FIRST)
    record = result["listings"]["example-imaging:42"]
    assert record["title"] == "Data Science Intern"
    assert record["company"] == "Example Imaging"
    assert record["location"] == "Edmonton, AB"
    assert record["work_term"] == "Summer 2027"
    assert record["pay"] == "Not disclosed"
    assert record["disciplines"] == ["Data Science"]
    assert record["discipline_evidence"] == {
        "Data Science": [
            {"text": "Data Science Intern", "kind": "title", "basis": "relevance", "url": posting_url},
        ],
    }


def test_discipline_evidence_covers_titles_accepted_fields_and_responsibilities(role):
    role["text"] = "Data Science Intern (Fall 2027)"
    role["descriptionPlain"] = (
        "Our company also offers aerospace engineering services.\n"
        "What you will be doing\n"
        "Use Python to process images.\n"
        "Design and test printed circuit boards for the sensor prototype.\n"
        "Qualifications\n"
        "Applicants in Computer Science, Mathematics, or Physics are welcome.\n"
        "Une formation en mathématiques constitue un atout."
    )
    role["lists"] = []
    record = assess(posting(role), SOURCE)
    assert record["disciplines"] == ["Data Science", "Electrical Engineering", "Computer Science", "Mathematics", "Physics"]
    assert set(record["discipline_evidence"]) == set(record["disciplines"])
    assert record["discipline_evidence"]["Electrical Engineering"][0]["text"] == (
        "Design and test printed circuit boards for the sensor prototype."
    )
    assert record["discipline_evidence"]["Computer Science"][0]["text"] == (
        "Applicants in Computer Science, Mathematics, or Physics are welcome."
    )
    assert record["discipline_evidence"]["Mathematics"][0]["url"] == role["hostedUrl"]
    assert record["discipline_evidence"]["Electrical Engineering"][0]["basis"] == "relevance"
    assert record["discipline_evidence"]["Mathematics"][0]["basis"] == "explicit_education"


def test_academic_programs_are_distinct_from_job_functions_and_skills(role):
    role["text"] = "Quality Engineering Intern (Fall 2027)"
    role["descriptionPlain"] = (
        "Responsibilities\nSupport testing and manufacturing. Use GIS and Python for mapping.\n"
        "Education\nDiplôme en géographie, en génie de la géomatique ou en statistique.\n"
        "Qualifications\nFamiliarity with Systems Engineering, Machine Learning, and GIS.\n"
        "A degree in Mathematics or Statistics with experience in Finance."
    )
    role["lists"] = []
    record = assess(posting(role), SOURCE)
    assert record["disciplines"] == ["Geography", "Geomatics Engineering", "Statistics", "Mathematics"]
    for excerpts in record["discipline_evidence"].values():
        assert all(entry["kind"] == "education" and entry["basis"] == "explicit_education" for entry in excerpts)


def test_full_program_list_with_shared_engineering_suffix_is_retained(role):
    role["text"] = "Launch Systems Engineering Intern (Fall 2027)"
    role["descriptionPlain"] = (
        "Currently enrolled in a program in mechanical, electrical, aerospace, mechatronics, or robotics engineering."
    )
    role["lists"] = []
    record = assess(posting(role), SOURCE)
    assert record["disciplines"] == [
        "Systems Engineering", "Mechanical Engineering", "Electrical Engineering", "Aerospace Engineering",
        "Mechatronics Engineering", "Robotics Engineering",
    ]
    assert record["discipline_evidence"]["Systems Engineering"][0]["basis"] == "relevance"
    assert record["discipline_evidence"]["Robotics Engineering"][0]["basis"] == "explicit_education"


@pytest.mark.parametrize("line, expected", [
    ("Pursuing a Physics or Mathematics degree, familiarity with Statistics.", ["Physics", "Mathematics"]),
    ("Degree in Computer Science, knowledge of Finance and Accounting.", ["Computer Science"]),
    ("B.Sc. in Computer Science, Geography or Geomatics.", ["Computer Science", "Geography", "Geomatics"]),
    ("We are seeking motivated Mechanical Engineering students for winter and summer term positions.",
     ["Mechanical Engineering"]),
    ("We presented our research to Mechanical Engineering students last year.", []),
])
def test_program_lists_exclude_separately_listed_skills(line, expected):
    assert list(education_programs(line)) == expected


def complete_fixture(role):
    role["text"] = "Research Intern"
    role["descriptionPlain"] = "This is a student placement.\nWork term: Fall 2027."
    role["additionalPlain"] = ""
    role["lists"] = [{"text": "Qualifications", "content": "<li>Enrolled in a degree in Data Science.</li>"}]


@pytest.mark.parametrize("field", FIELDS)
def test_missing_mandatory_field_withholds_requisition_without_blocking_employer(workspace, role, field):
    complete_fixture(role)
    if field == "title":
        role.pop("text")
    elif field == "company":
        sources = [{**SOURCE, "name": "TBD"}]
        (workspace / "internship_data/sources.json").write_text(json.dumps(sources))
    elif field == "location":
        role["categories"].pop("location")
        role["categories"].pop("allLocations")
    elif field == "work_term":
        role["descriptionPlain"] = "This is a student placement.\nDate posted: November 2026."
    elif field == "disciplines":
        role["text"] = "Quality Engineering Intern"
        role["lists"] = [
            {"text": "Qualifications", "content": "<li>Python and GIS for manufacturing and quality testing.</li>"},
        ]

    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    state = refresh(workspace, board, FIRST)
    assert not state["listings"]
    assert state["summary"]["employers_checked"] == [SOURCE["id"]]
    assert state["summary"]["withheld_required_fields"] == {"total": 1, "by_field": {field: 1}}
    review = json.loads((workspace / "internship_data/review.json").read_bytes())
    assert review[key(role)]["missing_fields"] == [field]
    assert review[key(role)]["posting_url"] == role["hostedUrl"]
    if field == "disciplines":
        assert "does not support an academic program" in review[key(role)]["review_reason"]
    assert role["hostedUrl"] not in (workspace / "README.md").read_text()


def test_live_review_retries_and_publishes_when_missing_term_arrives(workspace, role):
    complete_fixture(role)
    role["descriptionPlain"] = "This is a student placement."
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    assert not refresh(workspace, board, FIRST)["listings"]

    board.pages[0] = []
    role["descriptionPlain"] += "\nThe internship begins on May 3, 2027."
    state = refresh(workspace, board, SECOND)
    record = state["listings"][key(role)]
    assert record["work_term"] == "Summer 2027"
    assert record["pay"] == "Not disclosed"
    assert record["first_seen"] == FIRST.isoformat()
    assert record["last_verified"] == SECOND.isoformat()
    assert state["summary"]["withheld_required_fields"] == {"total": 0, "by_field": {}}
    assert json.loads((workspace / "internship_data/review.json").read_bytes()) == {}


@pytest.mark.parametrize("cached_program", [True, False])
def test_outage_reclassifies_saved_evidence_without_publishing_legacy_labels(workspace, role, cached_program):
    complete_fixture(role)
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    state = refresh(workspace, board, FIRST)
    old_badge = next((workspace / BADGE_DIR).glob("data-science-*.png"))
    record = state["listings"][key(role)]
    record["disciplines"] = ["Geographic Information Systems (GIS)"]
    record["discipline_evidence"] = {record["disciplines"][0]: [{
        "text": "Degree in Geography. Familiarity with GIS." if cached_program else "Familiarity with GIS.",
        "kind": "qualifications", "url": role["hostedUrl"],
    }]}
    (workspace / "internship_data/listings.json").write_text(json.dumps(state))
    board.pages[0] = 503
    board.detail[role["id"]] = 503

    result = refresh(workspace, board, SECOND)
    assert "Geographic Information Systems (GIS)" not in (workspace / "README.md").read_text()
    assert not old_badge.exists()
    if cached_program:
        record = result["listings"][key(role)]
        assert record["disciplines"] == ["Geography"]
        assert record["pending_recheck"]
    else:
        assert not result["listings"]
        review = json.loads((workspace / "internship_data/review.json").read_bytes())
        assert review[key(role)]["missing_fields"] == ["disciplines"]


@pytest.mark.parametrize("outage", [True, False])
def test_existing_rows_with_missing_fields_are_not_republished(workspace, role, outage):
    complete_fixture(role)
    setup(workspace)
    board = FixtureBoard()
    board.add(role)
    state = refresh(workspace, board, FIRST)
    assert key(role) in state["listings"]
    # Simulate an older snapshot that allowed a missing field, and a posting that still lacks it.
    state["listings"][key(role)]["work_term"] = "N/A"
    (workspace / "internship_data/listings.json").write_text(json.dumps(state))
    role["descriptionPlain"] = "This is a student placement."
    if outage:
        board.pages[0] = 503
        board.detail[role["id"]] = 503
    second = refresh(workspace, board, SECOND)
    assert key(role) not in second["listings"]
    assert "Work term" in second["archive"][0]["removal_reason"]
    assert second["summary"]["withheld_required_fields"] == {"total": 1, "by_field": {"work_term": 1}}


@pytest.mark.parametrize("title,lines,expected", [
    ("Engineering Intern (Winter or Summer 2027)", [], "Winter/Summer 2027"),
    ("Stagiaire en informatique (hiver ou été 2027)", [], "Winter/Summer 2027"),
    ("Intern, Finance (2027)", ["We are seeking a dynamic and motivated Summer Student to join our Finance team."],
     "Summer 2027"),
    ("Intern, Finance (2027)", ["We sponsored an event for summer students in the community."], None),
    ("Data Science Intern", ["May 2027 start"], "Summer 2027"),
    ("Data Science Intern", ["The internship begins on May 3, 2027."], "Summer 2027"),
    ("Data Science Intern", ["Start date:", "2027-05-03"], "Summer 2027"),
    ("Data Science Intern", ["Start date: May"], "Summer"),
    ("Data Science Intern", ["Placement term: Winter 2027"], "Winter 2027"),
    ("Stagiaire en informatique", ["Date de début : le 3 mai 2027"], "Summer 2027"),
    ("Data Science Intern", ["This is a 4 or 8 month position beginning as soon as late January 2027."], "Winter 2027"),
    ("Science Intern (Spring/Summer)", [], "Spring/Summer"),
    ("Science Intern (Spring 2027)", ["Start date: May 3, 2027"], "Spring 2027"),
    ("Science Intern", ["Posted in November 2026", "Applications open in Winter 2027"], None),
    ("Science Intern", ["Our group was founded in Winter 2022.", "The May 2027 start of our next project is exciting."], None),
    ("Spring Mechanism Intern", ["Start your career this summer with our award-winning company."], None),
])
def test_work_term_is_based_on_student_work_start(title, lines, expected):
    assert work_term(title, lines) == expected

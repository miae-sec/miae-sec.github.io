import json

from PIL import Image, ImageFont

from internship_tracker.disciplines import PROGRAMS
from internship_tracker.publication import BADGE_DIMENSIONS, COLUMNS, PAGES_URL, badge_lines, location_filters
from internship_tracker.readme import marker_bounds
from internship_tracker.refresh import refresh, setup

from test_internship_tracker import FIRST, ORIGINAL, SECOND, FixtureBoard, key, role, variant, workspace


def test_province_only_and_country_only_locations_supply_no_city_option():
    assert location_filters({"location": "NU; Canada", "regions": ["NU"]}) == {
        "region:NU": {"label": "Nunavut", "group": "Province or territory"},
        "canada": {"label": "Canada (location unspecified)", "group": "Other locations"},
    }


def contrast(first, second):
    def luminance(hex_color):
        channels = (int(hex_color[index:index + 2], 16) / 255 for index in (1, 3, 5))
        linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
                  for value in channels]
        return sum(channel * weight for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def test_every_program_fits_the_same_badge_without_reducing_font_size():
    font = ImageFont.load_default(size=BADGE_DIMENSIONS["font-size"])
    split = {label: badge_lines(label) for label in PROGRAMS}
    assert len(split["Mathematics"]) == 1
    assert len(split["Human Resources Management"]) == 2
    for label, lines in split.items():
        assert " ".join(lines) == label
        assert 1 <= len(lines) <= 2
        assert all(font.getlength(line) <= BADGE_DIMENSIONS["width"] - 2 * BADGE_DIMENSIONS["padding"]
                   for line in lines)


def test_weekly_refresh_publishes_shared_links_locations_badges_and_columns(workspace, role):
    setup(workspace)
    readme_path = workspace / "README.md"
    before = readme_path.read_bytes()
    other = variant(role, 7, text="Data Science Intern (Fall 2027)", categories={
        "location": "Toronto, ON",
        "allLocations": ["Edmonton, AB", "Remote – Canada"],
        "commitment": "Internship",
    })
    other["lists"] = [{"text": "Qualifications", "content": "<li>Studying Mathematics or Computer Science</li>"}]
    board = FixtureBoard()
    board.add(role)
    board.add(other)
    refresh(workspace, board, FIRST)

    data_path = workspace / "internship_data/listings.json"
    first_data = json.loads(data_path.read_bytes())
    first_readme = readme_path.read_text()
    view = first_data["presentation"]
    assert set(view["listing_order"]) == {key(role), key(other)}
    assert view["columns"] == [{"field": field, "label": label} for field, label in COLUMNS.items()]
    assert f"[Filter internships by location, discipline, or company →]({PAGES_URL})\n\n| Position |" in first_readme
    record = first_data["listings"][key(other)]
    assert record["listing_url"] == other["applyUrl"]
    assert f"[{record['title']}]({record['listing_url']})" in first_readme
    assert {"region:ON", "city:toronto:ON", "region:AB", "city:edmonton:AB", "remote"} == set(record["location_filters"])
    assert record["location_filters"]["remote"]["label"] == "Remote – Canada"

    for line in first_data["listings"].values():
        for label in line["disciplines"]:
            style = view["discipline_badges"][label]
            image_file = workspace / style["image"]
            assert f"![{label}]({style['image']})" in first_readme
            assert contrast(style["text"], style["background"]) >= 4.5
            assert image_file.stat().st_size < 3500
            with Image.open(image_file) as image:
                assert image.mode == "RGBA"
                assert image.size == (BADGE_DIMENSIONS["width"], BADGE_DIMENSIONS["height"])
                assert image.getpixel((0, 0))[3] == 0

    board.web[role["applyUrl"]] = b"<main>This job is no longer available.</main>"
    refresh(workspace, board, SECOND)
    second_data = json.loads(data_path.read_bytes())
    assert second_data["presentation"]["listing_order"] == [key(other)]
    assert role["applyUrl"] not in readme_path.read_text()
    assert record["listing_url"] in readme_path.read_text()
    assert second_data["presentation"]["discipline_badges"]["Data Science"] == view["discipline_badges"]["Data Science"]
    after = readme_path.read_bytes()
    start_before, end_before = marker_bounds(before)
    start_after, end_after = marker_bounds(after)
    assert after[:len(ORIGINAL)] == ORIGINAL
    assert before[:start_before] == after[:start_after]
    assert before[end_before:] == after[end_after:]

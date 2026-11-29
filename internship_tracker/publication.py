"""Shared presentation data for the README and the GitHub Pages view."""

import hashlib
import re
from io import BytesIO
from urllib.parse import quote, urlsplit

from PIL import Image, ImageDraw, ImageFont

from .eligibility import canadian_location
from .text import fold

PAGES_URL = "https://miae.ca/internships/"
SITE_DIR = "internships"
BADGE_DIMENSIONS = {"width": 150, "height": 42, "font-size": 13, "line-height": 15, "padding": 8}
BADGE_FILE = re.compile(r"[a-z0-9-]+-[0-9a-f]{8}\.png")
COLUMNS = {
    "title": "Position",
    "company": "Hiring company",
    "location": "Location",
    "work_term": "Work term",
    "duration": "Duration",
    "extension_possible": "Extension possible",
    "security_clearance": "Security clearance",
    "pay": "Pay",
    "disciplines": "Discipline(s)",
    "undergraduate_required": "Undergraduate required?",
    "return_to_school": "Must return to school afterward?",
    "minimum_semesters": "Minimum semesters completed",
}
REGION_NAMES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NT": "Northwest Territories", "NS": "Nova Scotia",
    "NU": "Nunavut", "ON": "Ontario", "PE": "Prince Edward Island", "QC": "Québec",
    "SK": "Saskatchewan", "YT": "Yukon",
}
REMOTE = "Remote – Canada"
BRAND_PROPERTIES = ("miae-blue", "dark-blue", "miae-red", "grey", "light-grey", "surface", "text")


def listing_url(record):
    for key in ("application_url", "listing_url", "posting_url"):
        value = record.get(key)
        if value:
            parsed = urlsplit(value)
            if parsed.scheme == "https" and parsed.netloc:
                return quote(value, safe=":/?&=%+@.-_~#")
    raise ValueError(f"Missing verified destination for requisition {record['requisition_id']}")


def location_filters(record):
    options = {}
    for value in record.get("regions", []):
        if value in REGION_NAMES:
            options[f"region:{value}"] = {"label": REGION_NAMES[value], "group": "Province or territory"}

    # Each Canadian location is already resolved and separated by the geography parser.
    for location in record["location"].split("; "):
        if location == REMOTE:
            options["remote"] = {"label": REMOTE, "group": "Remote"}
            continue
        if location in REGION_NAMES:
            options[f"region:{location}"] = {"label": REGION_NAMES[location], "group": "Province or territory"}
            continue
        if location == "Canada":
            options["canada"] = {"label": "Canada (location unspecified)", "group": "Other locations"}
            continue
        geography = canadian_location([location], None, None, [])
        region = next((value for value in geography.regions if value in REGION_NAMES), None)
        city = location.split(",", 1)[0].strip()
        if region:
            options[f"region:{region}"] = {"label": REGION_NAMES[region], "group": "Province or territory"}
        options[f"city:{fold(city)}:{region or 'CA'}"] = {
            "label": f"{city}, {REGION_NAMES[region] if region else 'Canada'}",
            "group": "City",
        }
    return options


def read_brand(stylesheet):
    css = stylesheet.read_text()
    tokens = {}
    for name in BRAND_PROPERTIES:
        match = re.search(rf"(?m)^\s*--{name}:\s*(#[0-9a-fA-F]{{6}})\s*;", css)
        if not match:
            raise ValueError(f"Unable to find MIAE brand token --{name} in {stylesheet.name}")
        tokens[name] = match[1].lower()
    return tokens


def tint(color, towards, percentage):
    first = tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))
    second = tuple(int(towards[index:index + 2], 16) for index in (1, 3, 5))
    channels = (round(a + (b - a) * percentage) for a, b in zip(first, second))
    return "#" + "".join(f"{value:02x}" for value in channels)


def badge_style(label, brand):
    blue, red, grey, navy = (brand[name] for name in ("miae-blue", "miae-red", "grey", "dark-blue"))
    accents = (blue, red, grey, tint(blue, red, 0.48), tint(blue, grey, 0.55), tint(red, navy, 0.55))
    digest = hashlib.sha256(fold(label).encode()).hexdigest()
    accent = accents[int(digest[:8], 16) % len(accents)]
    slug = re.sub(r"[^a-z0-9]+", "-", fold(label)).strip("-") or "discipline"
    return {
        "image": f"{SITE_DIR}/badges/{slug}-{digest[:8]}.png",
        "background": tint(accent, "#ffffff", 0.88),
        "border": tint(accent, "#ffffff", 0.63),
        "text": tint(accent, navy, 0.68),
        "lines": badge_lines(label),
    }


def badge_lines(label):
    font = ImageFont.load_default(size=BADGE_DIMENSIONS["font-size"])
    capacity = BADGE_DIMENSIONS["width"] - 2 * BADGE_DIMENSIONS["padding"]
    if font.getlength(label) <= capacity:
        return [label]
    words = label.split()
    pairs = [(" ".join(words[:index]), " ".join(words[index:])) for index in range(1, len(words))]
    lines = min(pairs, key=lambda pair: max(map(font.getlength, pair)), default=(label,))
    if max(map(font.getlength, lines)) > capacity:
        raise ValueError(f"Academic program does not fit on a two-line discipline badge: {label}")
    return list(lines)


def badge_png(style):
    width, height = BADGE_DIMENSIONS["width"], BADGE_DIMENSIONS["height"]
    font = ImageFont.load_default(size=BADGE_DIMENSIONS["font-size"])
    line_height = BADGE_DIMENSIONS["line-height"]
    image = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2,
                           fill=style["background"], outline=style["border"])
    center_y = height / 2 - (len(style["lines"]) - 1) * line_height / 2
    for line in style["lines"]:
        draw.text((width / 2, center_y), line, fill=style["text"], font=font, anchor="mm")
        center_y += line_height
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def prepare_publication(root, state):
    """Prepare both views from the records already approved by the weekly refresh."""
    listings = state["listings"]
    ordered = sorted(listings, key=lambda key: (
        listings[key]["title"].casefold(), listings[key]["company"], listings[key]["requisition_id"],
    ))
    ordered.sort(key=lambda key: listings[key]["first_seen"], reverse=True)
    brand = read_brand(root / "style.css")
    badges = {}
    for key in ordered:
        record = listings[key]
        record["listing_url"] = listing_url(record)
        record["location_filters"] = location_filters(record)
        for label in record["disciplines"]:
            if label not in badges:
                badges[label] = badge_style(label, brand)

    state["presentation"] = {
        "columns": [{"field": key, "label": label} for key, label in COLUMNS.items()],
        "listing_order": ordered,
        "discipline_badges": badges,
    }
    css = "/* Generated from the MIAE tokens in ../style.css. */\n:root {\n"
    css += "".join(f"  --{name}: {color};\n" for name, color in brand.items())
    css += "".join(f"  --badge-{name}: {size}px;\n" for name, size in BADGE_DIMENSIONS.items())
    assets = [(root / SITE_DIR / "palette.css", (css + "}\n").encode())]
    assets.extend((root / style["image"], badge_png(style)) for style in badges.values())
    return assets


def prune_badges(root, state):
    active = {root / style["image"] for style in state["presentation"]["discipline_badges"].values()}
    for path in (root / SITE_DIR / "badges").glob("*.png"):
        if BADGE_FILE.fullmatch(path.name) and path not in active:
            path.unlink()

"""Byte-preserving setup and rendering for the README listings."""

import re

from .eligibility import REQUIRED_FIELDS
from .publication import COLUMNS

HEADING = b"## Canadian Aerospace Internships"
START = b"<!-- INTERNSHIPS:START -->"
END = b"<!-- INTERNSHIPS:END -->"
def line_matches(content, line):
    return list(re.finditer(rb"(?m)^" + re.escape(line) + rb"(?:\r?$)", content))


def marker_bounds(content):
    starts, ends = line_matches(content, START), line_matches(content, END)
    if content.count(START) != 1 or content.count(END) != 1 or not starts or not ends:
        raise ValueError("README.md requires exactly one INTERNSHIPS:START and one INTERNSHIPS:END marker on their own lines")
    start, end = starts[0].end(), ends[0].start()
    if start >= end:
        raise ValueError("README.md INTERNSHIPS:START must come before INTERNSHIPS:END")
    return start + 1, end


def setup_section(content):
    headings = line_matches(content, HEADING)
    if len(headings) > 1:
        raise ValueError("README.md has more than one Canadian Aerospace Internships heading")
    if START in content or END in content:
        start, end = marker_bounds(content)
        if not headings or content[headings[0].end():start].strip() != START:
            raise ValueError("README.md internship markers must sit under the Canadian Aerospace Internships heading")
        if content[end + len(END):].strip():
            raise ValueError("README.md Canadian Aerospace Internships must be the final section")
        return content

    newline = b"\r\n" if b"\r\n" in content and b"\n" not in content.replace(b"\r\n", b"") else b"\n"
    initial = b"Weekly refresh pending."
    if headings:
        boundary = min(headings[0].end() + 1, len(content))
        head, body = content[:boundary], content[boundary:]
        if re.search(rb"(?m)^#{1,2}[ \t]+", body):
            raise ValueError("README.md Canadian Aerospace Internships must be the final section")
        if not head.endswith(b"\n"):
            head += newline
        head += newline
        if not body.strip():
            body += initial
        if not body.endswith(b"\n"):
            body += newline
    else:
        blank_line = newline if content.endswith(b"\n") else newline * 2
        head = content + blank_line + HEADING + newline + newline
        body = initial + newline
    return head + START + newline + newline + body + newline + END + newline


def escape(text):
    safe = str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\|`*_\[\]~])", r"\\\1", " ".join(safe.split()))


def listings_text(state, sources, badges):
    rows = sorted(state["listings"].values(), key=lambda record: (
        record["title"].casefold(), record["company"], record["requisition_id"],
    ))
    rows.sort(key=lambda record: record["first_seen"], reverse=True)
    last_success = state["last_successful_refresh"] or "Pending"
    summary = state["summary"]
    counts = summary["counts"]
    no_openings = ", ".join(escape(sources[key].get("name") or key) for key in summary["employers_with_no_qualifying_openings"])
    withheld = summary["withheld_required_fields"]
    missing = " · ".join(f"{label} {withheld['by_field'][key]}" for key, label in REQUIRED_FIELDS.items()
                         if key in withheld["by_field"])
    regions = " · ".join(f"{region} {number}" for region, number in sorted(summary["published_by_region"].items()))
    failures = [
        escape(f"{sources[key].get('name') or key} ({', '.join(details['issues'])})")
        for key, details in state["sources"].items() if details["issues"]
    ]
    coverage = summary["source_coverage_by_region"]
    regional_checks = " · ".join(f"{region} {len(result['checked'])}/{len(result['enabled'])}"
                                for region, result in coverage.items())
    gaps = ", ".join(region for region, result in coverage.items() if not result["enabled"])
    unchecked = ", ".join(region for region, result in coverage.items() if result["enabled"] and not result["checked"])
    pending = sum(bool(row.get("pending_recheck")) for row in rows)
    lines = [
        "Includes internships with confirmed pay or undisclosed compensation. Explicitly unpaid roles are excluded.",
        "",
        f"**Last successful refresh** {last_success} · **Last attempted refresh** {state['last_attempt']} · **Listed roles** {len(rows)}",
        "",
        "**Sources with checks pending** " + (" · ".join(failures) if failures else "None"),
        "",
        f"**Employer checks** {len(summary['employers_checked'])} completed · {len(summary['sources_failed'])} failed or incomplete · {len(summary['sources_not_checked'])} disabled",
        "",
        f"**Regional source coverage (completed/enabled)** {regional_checks}",
        "",
        f"**Regions without an enabled source** {gaps or 'None'} · **Regions with enabled sources but no completed check** {unchecked or 'None'}",
        "",
        "**Checked employers with no qualifying openings** " + (no_openings or "None"),
        "",
        "**Listed openings by province or territory** " + (regions or "None"),
        "",
        f"**Vacancy checks** {counts.get('discovered', 0)} found · {counts.get('not_internship', 0)} outside the internship scope · "
        f"{counts.get('location_excluded', 0)} excluded by location · {counts.get('failed_checks', 0)} requisition checks pending · "
        f"{counts.get('pay_unknown', 0)} with compensation undisclosed",
        "",
        f"**Withheld for missing required fields** {withheld['total']}" + (f" · {missing}" if missing else ""),
        "",
    ]
    if pending:
        lines.extend([f"{pending} listed role(s) are pending recheck (†). Their previous verification is retained.", ""])
    if not rows:
        lines.extend(["No verified openings in the monitored sources.", ""])
    if summary["compensation_not_disclosed"]:
        lines.extend(["<details>", "<summary>Listed roles with compensation undisclosed</summary>", ""])
        for key in summary["compensation_not_disclosed"]:
            row = state["listings"][key]
            lines.append(f"- {escape(row['title'])} ({escape(row['company'])})")
        lines.extend(["", "</details>", ""])
    lines.extend([
        "| " + " | ".join(COLUMNS.values()) + " |",
        "| " + " | ".join("---" for _ in COLUMNS) + " |",
    ])
    for row in rows:
        url = row["listing_url"]
        title = f"[{escape(row['title'])}]({url})"
        if row.get("pending_recheck"):
            title += " †"
        cells = [title]
        for field in list(COLUMNS)[1:]:
            value = row.get(field)
            if field == "disciplines":
                cells.append(" ".join(f"![{escape(label)}]({badges[label]})" for label in value))
                continue
            cells.append(escape(value) if value is not None and value != "" else "N/A")
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def render_readme(content, state, sources, badges):
    start, end = marker_bounds(content)
    newline = b"\r\n" if content[start-2:start] == b"\r\n" else b"\n"
    return content[:start] + newline.join([b"", *(line.encode() for line in listings_text(state, sources, badges)), b"", b""]) + content[end:]

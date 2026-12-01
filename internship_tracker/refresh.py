"""Weekly discovery, independent revalidation and publication."""

import json
import os
from collections import Counter
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

import fcntl

from .bamboohr import BambooHR
from .collage import Collage
from .disciplines import migrate_discipline_evidence
from .eligibility import (
    CLOSED, PROVINCES, REQUIRED_FIELDS, assess, canadian_location, fold, is_placement,
    meaningful_title, missing_required_fields, parse_deadline,
)
from .greenhouse import Greenhouse
from .http import CheckError
from .jazzhr import JazzHR
from .lever import Lever
from .maritime_launch import MaritimeLaunch
from .oracle import OracleCandidateExperience
from .publication import prepare_publication, prune_badges
from .readme import marker_bounds, render_readme, setup_section
from .rippling import Rippling, RipplingHosted

COLLECTORS = {
    "lever": Lever,
    "greenhouse": Greenhouse,
    "collage": Collage,
    "rippling": Rippling,
    "rippling_hosted": RipplingHosted,
    "maritime_launch": MaritimeLaunch,
    "bamboohr": BambooHR,
    "jazzhr": JazzHR,
    "oracle_candidate_experience": OracleCandidateExperience,
}
DATA_DIR = "internship_data"
COUNTS = ("discovered", "not_internship", "location_excluded", "sector_excluded", "unpaid",
          "pay_unknown", "geography_review", "missing_required_fields", "closed", "failed_checks", "verified_open")


@contextmanager
def workspace_lock(root):
    # Hold the lock on the directory so concurrent CLI runs need no lock file.
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def read_json(path, initial):
    return json.loads(path.read_bytes()) if path.exists() else initial


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def publish(files):
    pending = []
    try:
        for path, content in files:
            if path.exists() and path.read_bytes() == content:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as staged:
                temporary = Path(staged.name)
                pending.append((temporary, path))
                staged.write(content)
            temporary.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o644)
        for temporary, path in pending:
            temporary.replace(path)
    finally:
        for temporary, _ in pending:
            temporary.unlink(missing_ok=True)


def setup(root):
    path = root / "README.md"
    with workspace_lock(root):
        publish([(path, setup_section(path.read_bytes()))])


def check_links(collector, identifier, previous, role):
    old = (previous["posting_url"], previous["application_url"]) if previous else None
    current = (role.posting_url, role.apply_url) if role else None
    earlier = collector.verify(identifier, *old) if old and old != current else None
    latest = collector.verify(identifier, *current) if current else earlier
    if earlier and current and not all(result.status == "open" for result in latest):
        # The currently advertised link takes precedence, but a functioning old URL is
        # usable while an alternative application URL is broken or still propagating.
        if all(result.status == "open" for result in earlier):
            return earlier
    return latest


def check_role(collector, identifier, previous, scan_complete, today, source, discovered_placement):
    role = None
    detail_checked = True
    detail_error = None
    try:
        role = collector.detail(identifier)
    except CheckError as exc:
        detail_checked = False
        detail_error = str(exc)

    if role:
        if any(CLOSED.search(fold(line)) for line in role.lines):
            return "closed", "Employer marks the requisition closed"
        deadline = parse_deadline(role.lines)
    else:
        saved_deadline = previous.get("application_deadline") if previous else None
        deadline = date.fromisoformat(saved_deadline) if saved_deadline else None
    if deadline and deadline < today:
        return "closed", f"Application deadline passed on {deadline.isoformat()}"

    fields, rejection = None, None
    if role:
        placement = is_placement(role.title, role.commitment, "\n".join(role.lines))
        if not placement and not (discovered_placement and not meaningful_title(role.title)):
            rejection = "not_internship"
        else:
            geography = canadian_location(role.locations, role.country, role.workplace, role.lines)
            if geography.outside_canada:
                rejection = "location_excluded"
            else:
                fields = assess(role, source, geography, placement_confirmed=True)
                if not fields:
                    rejection = "sector_excluded"
        if rejection and not previous:
            return "filtered", rejection
    links = check_links(collector, identifier, previous, role)
    if links:
        posting, application = links
        if role and application.status == "open" and posting.status in ("open", "moved", "missing"):
            if scan_complete or not previous:
                if rejection:
                    return "filtered", rejection
                return "open", (role, fields, posting.url, application.url, deadline)
            return "pending", "Source vacancy scan was incomplete"
        for destination in links:
            if destination.status == "closed":
                return "closed", destination.reason
        # The current feed and detail response together establish whether a same-ID
        # replacement exists.  A missing listing on its own proves nothing.
        if scan_complete and detail_checked and posting.status != "pending" and application.status in ("gone", "moved"):
            return "closed", application.reason
        for destination in links:
            if destination.status == "pending":
                return "pending", destination.reason
    if detail_error:
        return "pending", detail_error
    return "pending", "Could not verify requisition details and a working application"


def saved_record(identifier, source, previous, checked, today):
    role, fields, posting_url, application_url, deadline = checked
    return {
        **fields,
        "source_id": source["id"],
        "requisition_id": identifier,
        "title": role.title,
        "posting_url": posting_url or role.posting_url,
        "listing_url": application_url,
        "application_url": application_url,
        "first_seen": previous["first_seen"] if previous else today.isoformat(),
        "last_verified": today.isoformat(),
        "application_deadline": deadline.isoformat() if deadline else None,
        "pending_recheck": None,
    }


def mark_missing_fields(record):
    missing = missing_required_fields(record)
    record["missing_fields"] = missing
    if missing:
        description = ", ".join(REQUIRED_FIELDS[field] for field in missing)
        record["review_reason"] = f"Required information missing or unsupported ({description})"
        if "disciplines" in missing:
            record["review_reason"] += ". Available official posting evidence does not support an academic program."
    return bool(missing)


def remove_listing(state, key, today, reason):
    state["archive"].append({
        **state["listings"].pop(key), "removed_on": today.isoformat(), "removal_reason": reason,
    })


def refresh_source(source, collector, state, review, today):
    source_id = source["id"]
    listings = state["listings"]
    previous = {
        key: row for key, row in (review | listings).items() if row["source_id"] == source_id
    }
    identifiers = {row["requisition_id"] for row in previous.values()}
    issues = []
    stats = dict.fromkeys(COUNTS, 0)
    discovered = set()
    internship_ids = set()
    try:
        for vacancy in collector.discover():
            discovered.add(vacancy.requisition_id)
            if is_placement(vacancy.title, vacancy.commitment, vacancy.description):
                internship_ids.add(vacancy.requisition_id)
                # Location restrictions and Canadian remote eligibility can appear only in the full posting.
                identifiers.add(vacancy.requisition_id)
    except CheckError as exc:
        issues.append(str(exc))
    scan_complete = not issues
    stats["discovered"] = len(discovered)
    stats["not_internship"] = len(discovered - internship_ids - identifiers)
    for identifier in sorted(identifiers):
        key = f"{source_id}:{identifier}"
        old = previous.get(key)
        status, value = check_role(collector, identifier, old, scan_complete, today, source, identifier in internship_ids)
        if status == "pending":
            stats["failed_checks"] += 1
            if old:
                old["pending_recheck"] = value
            continue
        reason = None
        record = None
        if status == "closed":
            stats["closed"] += 1
            reason = value
        elif status == "filtered":
            stats[value] += 1
            reason = "Posting no longer meets eligibility requirements"
        else:
            record = saved_record(identifier, source, old, value, today)
            if record["paid_status"] == "unpaid":
                stats["unpaid"] += 1
                reason = "Employer explicitly states the placement is unpaid"
                record = None
            elif mark_missing_fields(record):
                stats["missing_required_fields"] += 1
                if "location" in record["missing_fields"]:
                    stats["geography_review"] += 1
                reason = record["review_reason"]
            else:
                stats["verified_open"] += 1
                if record["paid_status"] == "unknown":
                    stats["pay_unknown"] += 1
        published = record is not None and not record["review_reason"]
        if key in listings and not published:
            remove_listing(state, key, today, reason)
        review.pop(key, None)
        if published:
            listings[key] = record
        elif record:
            review[key] = record

    if stats["failed_checks"]:
        issues.append(f"{stats['failed_checks']} requisition check(s) pending")
    before = state["sources"].get(source_id, {})
    state["sources"][source_id] = {
        "issues": issues,
        "scan_complete": scan_complete,
        "counts": stats,
        "last_successful_check": before.get("last_successful_check") if issues else today.isoformat(),
    }


def summarize(state, sources, review):
    checked = sorted(key for key, source in state["sources"].items() if not source["issues"])
    failures = sorted(key for key, item in state["sources"].items() if item["issues"] and sources[key].get("enabled"))
    coverage = {region: {"enabled": [], "checked": [], "failed": []} for region in sorted(PROVINCES)}
    for key, source in sorted(sources.items()):
        if source.get("enabled"):
            for region in source.get("coverage_regions", []):
                coverage[region]["enabled"].append(key)
                if key in checked:
                    coverage[region]["checked"].append(key)
                elif key in failures:
                    coverage[region]["failed"].append(key)
    counts = Counter()
    for item in state["sources"].values():
        counts.update(item.get("counts", {}))
    regions = Counter()
    for role in state["listings"].values():
        if "regions" in role:
            regions.update(set(role["regions"]))
        else:
            previous = canadian_location([role["location"]] if role.get("location") else [], None, None, [])
            regions.update(previous.regions or ["Canada – province unspecified"])
    missing_counts = Counter()
    withheld = 0
    for record in review.values():
        missing = record.get("missing_fields", [])
        if missing:
            withheld += 1
            missing_counts.update(missing)
    return {
        "employers_checked": checked,
        "sources_failed": failures,
        "source_coverage_by_region": coverage,
        "sources_not_checked": [key for key, item in sources.items() if not item.get("enabled")],
        "employers_with_no_qualifying_openings": [
            key for key in checked if not state["sources"][key]["counts"]["verified_open"]
        ],
        "counts": dict(counts),
        "published_by_region": dict(regions),
        "compensation_not_disclosed": sorted(
            key for key, role in state["listings"].items() if role["paid_status"] == "unknown"
        ),
        "withheld_required_fields": {"total": withheld, "by_field": dict(missing_counts)},
    }


def source_registry(data_dir):
    entries = json.loads((data_dir / "sources.json").read_bytes())
    sources = {entry["id"]: entry for entry in entries}
    if len(sources) != len(entries):
        raise ValueError("Duplicate source IDs in internship_data/sources.json")
    if not any(source["enabled"] for source in sources.values()):
        raise ValueError("No employer sources enabled in internship_data/sources.json")
    for entry in entries:
        regions = entry.get("coverage_regions", [])
        if len(regions) != len(set(regions)) or set(regions) - PROVINCES.keys():
            raise ValueError(f"Invalid coverage_regions for {entry['id']}")
    return sources


def refresh(root, client, today):
    readme = root / "README.md"
    with workspace_lock(root):
        content = readme.read_bytes()
        marker_bounds(content)
        data_dir = root / DATA_DIR
        sources = source_registry(data_dir)
        data_path, review_path = data_dir / "listings.json", data_dir / "review.json"
        state = read_json(data_path, {
            "last_successful_refresh": None, "sources": {}, "listings": {}, "archive": [],
        })
        review = read_json(review_path, {})
        # Existing snapshots may include metadata from the retired interactive view.
        state.pop("presentation", None)
        for record in (*state["listings"].values(), *state["archive"], *review.values()):
            record.pop("location_filters", None)
        state["last_attempt"] = today.isoformat()

        for source_id, source in sources.items():
            if source["enabled"]:
                collector = COLLECTORS[source["collector"]](source, client)
                refresh_source(source, collector, state, review, today)
            else:
                state["sources"].pop(source_id, None)

        for row in (*state["listings"].values(), *review.values()):
            source_id = row["source_id"]
            if source_id not in state["sources"]:
                sources.setdefault(source_id, {"name": row.get("company") or source_id})
                state["sources"][source_id] = {
                    "issues": ["source disabled or missing"],
                    "last_successful_check": None,
                }
            if "source disabled or missing" in state["sources"][source_id]["issues"]:
                row["pending_recheck"] = "Source disabled or missing"
        active = set(sources)
        state["sources"] = {key: value for key, value in state["sources"].items() if key in active}
        if all(not source["issues"] for source in state["sources"].values()):
            state["last_successful_refresh"] = today.isoformat()

        # Recheck saved evidence when a source outage prevents a new classification.
        for key, record in list(state["listings"].items()):
            migrate_discipline_evidence(record)
            if mark_missing_fields(record):
                remove_listing(state, key, today, record["review_reason"])
                review[key] = record
        for record in review.values():
            migrate_discipline_evidence(record)
            mark_missing_fields(record)
        for record in state["archive"]:
            migrate_discipline_evidence(record)
        state["summary"] = summarize(state, sources, review)
        badges, assets = prepare_publication(root, state["listings"])
        output = render_readme(content, state, sources, badges)
        if readme.read_bytes() != content:
            raise ValueError("README.md changed during the refresh. Run the refresh again.")
        publish([*assets, (data_path, json_bytes(state)), (review_path, json_bytes(review)), (readme, output)])
        prune_badges(root, assets)
        return state

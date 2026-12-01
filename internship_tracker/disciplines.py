"""University programs and the posting evidence that supports each one."""

import re

from .text import compact, fold

PROGRAMS = {
    "Mechanical Engineering": r"mechanical engineering|genie mecanique",
    "Electrical Engineering": r"electrical engineering|genie electrique",
    "Aerospace Engineering": r"(?:aerospace|aeronautical) engineering|genie (?:aerospatiale?|aeronautique)",
    "Computer Engineering": r"computer engineering|genie informatique",
    "Software Engineering": r"software engineering|genie logiciel",
    "Industrial Engineering": r"industrial engineering|genie industriel",
    "Materials Engineering": r"materials? engineering|genie des materiaux",
    "Materials Science": r"materials? science|sciences? des materiaux",
    "Systems Engineering": r"systems engineering|genie (?:des )?systemes|ingenierie (?:des )?systemes",
    "Chemical Engineering": r"chemical engineering|genie chimique",
    "Civil Engineering": r"civil engineering|genie civil",
    "Mechatronics Engineering": r"mechatronics engineering|genie mecatronique|genie de la mecatronique",
    "Robotics Engineering": r"robotics engineering|genie robotique|genie de la robotique",
    "Geomatics Engineering": r"geomatics engineering|genie geomatique|genie de la geomatique",
    "Computer Science": r"computer science|sciences? informatiques?|(?<!genie )(?<!science )informatique",
    "Data Science": r"data science|sciences? des donnees",
    "Mathematics": r"mathematics|maths?|mathematiques",
    "Statistics": r"statistics|statistiques?",
    "Physics": r"physics|physique",
    "Geography": r"geography|geographie",
    "Geomatics": r"geomatics(?! engineering)|(?<!genie )(?<!genie de la )geomatique",
    "Business Administration": r"business administration|administration des affaires",
    "Commerce": r"commerce",
    "Accounting": r"accounting|comptabilite",
    "Finance": r"finance|finances",
    "Marketing": r"marketing|mercatique",
    "Economics": r"economics|sciences? economiques?",
    "Human Resources Management": r"human resources management|gestion des ressources humaines",
    "Supply Chain Management": r"supply chain management|gestion de la chaine d'approvisionnement",
    "Operations Management": r"operations management|gestion des operations",
    "Information Technology": r"information technology|technologies? de l'information",
    "Communications": r"communications?|sciences? de la communication",
    "Law": r"law|droit",
}
PROGRAM_PATTERNS = {
    label: re.compile(rf"\b(?:{pattern})\b") for label, pattern in PROGRAMS.items()
}
ENGINEERING_ALIASES = {
    "mechanical": "Mechanical Engineering", "mecanique": "Mechanical Engineering",
    "electrical": "Electrical Engineering", "electrique": "Electrical Engineering",
    "aerospace": "Aerospace Engineering", "aeronautical": "Aerospace Engineering",
    "aerospatial": "Aerospace Engineering", "aerospatiale": "Aerospace Engineering",
    "aeronautique": "Aerospace Engineering",
    "computer": "Computer Engineering", "informatique": "Computer Engineering",
    "software": "Software Engineering", "logiciel": "Software Engineering",
    "industrial": "Industrial Engineering", "industriel": "Industrial Engineering",
    "materials": "Materials Engineering", "systems": "Systems Engineering",
    "chemical": "Chemical Engineering", "chimique": "Chemical Engineering",
    "civil": "Civil Engineering", "mechatronics": "Mechatronics Engineering",
    "mecatronique": "Mechatronics Engineering", "robotics": "Robotics Engineering",
    "robotique": "Robotics Engineering", "geomatics": "Geomatics Engineering",
    "geomatique": "Geomatics Engineering",
}
SPECIALTIES = "|".join(ENGINEERING_ALIASES)
SEPARATOR = r"(?:\s*[,/&]\s*(?:(?:and|or|et|ou)\s+)?|\s+(?:and|or|et|ou)\s+)"
PROGRAM_SEPARATOR = re.compile(SEPARATOR)
SHARED_ENGINEERING = re.compile(
    rf"\b(?:(?:{SPECIALTIES})(?:{SEPARATOR}(?:{SPECIALTIES}))+\s+engineering|"
    rf"genies?\s+(?:{SPECIALTIES})(?:{SEPARATOR}(?:{SPECIALTIES}))+)\b"
)
SPECIALTY_PATTERN = re.compile(rf"\b(?:{SPECIALTIES})\b")

# Require a connection to academic study before interpreting a qualification as a program.
EDUCATION_LEAD = re.compile(
    r"\b(?:(?:degrees?|diplomas?|program(?:me)?s?|majors?|fields? of study|bachelor(?:'s)?|master(?:'s)?|phd)\s+(?:in|of)"
    r"|(?:enrolled|enrolment|students?|applicants?|candidates?)\s+(?:in|from)"
    r"|(?:studying|majoring in|pursuing)|(?:[bm]\.?\s*sc\.?|[bm]\.?\s*eng\.?)\s+in"
    r"|(?:diplomes?|baccalaureats?|maitrises?|doctorats?|programmes?|formations?|etudes?)\s+(?:en|de)"
    r"|(?:domaines? d'etudes|accepted (?:majors|programs?))\s*:)"
    r"\s*"
)
EDUCATION_END = re.compile(
    r"[;.!?]|(?:,\s*|\b(?:and|with|as well as)\s+)(?:experience|knowledge|skills|"
    r"familiarity|proficiency|ability)\b|\b(?:and have|and be|with at least|plus|"
    r"et (?:avoir|etre|une experience|des connaissances)|avec (?:experience|au moins))\b"
)
DEGREE_SUFFIX = re.compile(r"^\s+(?:degree|diploma|program(?:me)?|major)\b")
STUDENT_SUFFIX = re.compile(r"^\s+students?\b")
RECRUITING_STUDENTS = re.compile(r"\b(?:seeking|hiring|recruiting|looking for)\b[^.;!?]{0,90}$")
ACADEMIC_LIST_STOP = re.compile(
    r"\b(?:degree|diploma|program(?:me)?|enrolled|pursuing|students?|studying|"
    r"diplome|baccalaureat|maitrise|programme|formation|etudes|inscrit)\b"
)
RESPONSIBILITIES = re.compile(
    r"^(?:[•*–-]\s*)?(?:what (?:you'll do|you will (?:do|be doing))|"
    r"(?:your |key |core |primary |main )?(?:responsibilities|duties)|"
    r"(?:principales? )?(?:responsabilites|taches|missions)|ce que vous ferez)\s*:?$"
)
SECTION_END = re.compile(
    r"^(?:[•*–-]\s*)?(?:qualifications?|(?:minimum |preferred |required )?requirements?|"
    r"(?:required |preferred )?skills|education|what (?:you'll bring|we're looking for)|"
    r"who you are|exigences|profil recherche|formation|prerequis|about|benefits|compensation|"
    r"our (?:company|team|mission)|avantages|remuneration)\s*:?$"
)
EDUCATION_HEADING = re.compile(
    r"^(?:education(?: and qualifications)?|academic (?:requirements|qualifications)|"
    r"formation(?: requise)?|exigences scolaires)\s*:?$"
)
DUTY_START = re.compile(
    r"^(?:[•*–-]\s*)?(?:(?:you (?:will|'ll) |the (?:intern|student) will |vous )?"
    r"(?:design|develop|build|implement|maintain|test|validate|concevoir|developper|tester)\b)"
)
# These tasks describe substantive work in a program, even if the posting does not name it.
DUTY_PROGRAMS = {
    "Electrical Engineering": re.compile(
        r"\b(?:design|develop|test|validate|concevoir|developper|tester)\w*\b[^.;]{0,60}"
        r"\b(?:circuits?|circuit boards?|pcbs?|cartes electroniques?|circuits? imprimes?)\b"
    ),
    "Mechanical Engineering": re.compile(
        r"\b(?:design|develop|test|validate|concevoir|developper|tester)\w*\b[^.;]{0,60}"
        r"\b(?:mechanical assemblies|mechanical components|mecanismes|composants mecaniques)\b"
    ),
    "Software Engineering": re.compile(
        r"\b(?:design|build|develop|maintain|implement|concevoir|developper|maintenir)\w*\b[^.;]{0,55}"
        r"\b(?:software|backend services|applications logicielles|logiciels?)\b"
    ),
}
SOFTWARE_TITLE = re.compile(r"\b(?:software develop(?:er|ment)|developpement logiciel)\b")


def program_mentions(text):
    matches = [
        (match.start(), match.end(), label) for label, pattern in PROGRAM_PATTERNS.items()
        for match in pattern.finditer(text)
    ]
    shared = list(SHARED_ENGINEERING.finditer(text))
    for phrase in shared:
        matches.extend(
            (item.start(), item.end(), ENGINEERING_ALIASES[item[0]])
            for item in SPECIALTY_PATTERN.finditer(text, phrase.start(), phrase.end())
        )
    # An engineering specialty within a shared list does not also name the non-engineering program.
    matches = [
        (start, end, label) for start, end, label in matches
        if label not in ("Computer Science", "Geomatics")
        or not any(phrase.start() <= start < phrase.end() for phrase in shared)
    ]
    return sorted(matches)


def education_programs(text):
    normalized = fold(text)
    matches = []
    for cue in EDUCATION_LEAD.finditer(normalized):
        end = EDUCATION_END.search(normalized, cue.end())
        scope = normalized[cue.end():end.start() if end else len(normalized)]
        # A degree cue can follow a more general enrolment cue. Use the narrower one.
        if another := EDUCATION_LEAD.search(scope):
            scope = scope[:another.start()]
        matches.extend((cue.end() + start, label) for start, _, label in program_mentions(scope)
                       if not ACADEMIC_LIST_STOP.search(scope[:start]))
    mentions = program_mentions(normalized)
    for index, (start, end, label) in enumerate(mentions):
        if not (DEGREE_SUFFIX.match(normalized[end:]) or (
            STUDENT_SUFFIX.match(normalized[end:]) and RECRUITING_STUDENTS.search(normalized[:start])
        )):
            continue
        matches.append((start, label))
        cursor = start
        for earlier_start, earlier_end, earlier_label in reversed(mentions[:index]):
            if earlier_end > cursor:
                continue
            if not PROGRAM_SEPARATOR.fullmatch(normalized[earlier_end:cursor]):
                break
            matches.append((earlier_start, earlier_label))
            cursor = earlier_start
    return dict.fromkeys(label for _, label in sorted(matches))


def discipline_evidence(title, lines, qualification_lines, url):
    """Keep an official excerpt for each supported program and evidence type."""
    by_program = {}

    def record(labels, text, kind, basis):
        for label in labels:
            evidence = by_program.setdefault(label, {})
            evidence.setdefault(kind, {"text": text, "kind": kind, "basis": basis, "url": url})

    normalized_title = fold(title)
    labels = [label for _, _, label in program_mentions(normalized_title)]
    if SOFTWARE_TITLE.search(normalized_title):
        labels.append("Software Engineering")
    record(labels, title, "title", "relevance")

    section = None
    qualifications = dict.fromkeys(compact(line) for line in qualification_lines)
    for text in dict.fromkeys([*lines, *qualifications]):
        normalized = fold(text)
        if RESPONSIBILITIES.fullmatch(normalized):
            section = "responsibilities"
            continue
        if EDUCATION_HEADING.fullmatch(normalized):
            section = "education"
            continue
        if SECTION_END.fullmatch(normalized):
            section = None
            continue
        academic = education_programs(text)
        if section == "education" and not academic:
            mentions = program_mentions(normalized)
            if mentions and mentions[0][0] == 0 and not EDUCATION_END.search(normalized.rstrip(".")):
                # A standalone list directly under an education heading can name degrees
                # without repeating the degree qualifier on each line.
                _, end, _ = mentions[0]
                rest = normalized[end:].strip()
                if not rest or re.match(r"^(?:[,/&]|and\b|or\b|et\b|ou\b)", rest):
                    academic = [label for _, _, label in mentions]
        record(academic, text, "education", "explicit_education")
        if not academic and text not in qualifications and (section == "responsibilities" or DUTY_START.search(normalized)):
            relevance = [label for label, pattern in DUTY_PROGRAMS.items() if pattern.search(normalized)]
            record(relevance, text, "responsibilities", "relevance")

    return {label: list(excerpts.values()) for label, excerpts in by_program.items()}


def migrate_discipline_evidence(record):
    """Recheck legacy labels against stored excerpts while a full recheck is pending."""
    labels = record.get("disciplines") or []
    evidence = record.get("discipline_evidence") or {}
    if not labels or all(
        label in PROGRAMS and evidence.get(label) and all(
            entry.get("basis") in ("explicit_education", "relevance") for entry in evidence[label]
        ) for label in labels
    ):
        return
    excerpts = [entry for entries in evidence.values() for entry in entries if entry.get("text")]
    duties = [entry["text"] for entry in excerpts if entry.get("kind") == "responsibilities"]
    academic = [entry["text"] for entry in excerpts if entry.get("kind") in ("education", "qualifications")]
    checked = discipline_evidence(
        record.get("title") or "", ["Responsibilities", *duties, "Qualifications", *academic],
        academic, record["posting_url"],
    )
    record["disciplines"] = list(checked)
    record["discipline_evidence"] = checked

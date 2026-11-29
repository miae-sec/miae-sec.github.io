"""Map explicitly supported fields to labels and the text that supports them."""

import re

from .text import compact, fold

FIELDS = {
    "Mechanical Engineering": r"mechanical engineering|genie mecanique",
    "Electrical Engineering": r"electrical engineering|genie electrique",
    "Aerospace Engineering": r"(?:aerospace|aeronautical) engineering|genie (?:aerospatiale?|aeronautique)",
    "Computer Engineering": r"computer engineering|genie informatique",
    "Software Engineering": r"software engineering|genie logiciel",
    "Industrial Engineering": r"industrial engineering|genie industriel",
    "Systems Engineering": r"systems engineering|genie (?:des )?systemes|ingenierie (?:des )?systemes",
    "Chemical Engineering": r"chemical engineering|genie chimique",
    "Civil Engineering": r"civil engineering|genie civil",
    "Quality Engineering": r"quality engineering|genie de la qualite|ingenierie (?:de la )?qualite",
    "Manufacturing Engineering": r"manufacturing engineering|genie manufacturier|ingenierie manufacturiere",
    "Materials": r"materials? (?:science|engineering)|(?:science|genie) des materiaux",
    "Engineering": r"engineering student|degree in engineering|(?:study|studies) in engineering|etudes en genie|(?:engineering|genie) (?:intern|internship|stage)",
    "Avionics": r"avionics?|avioniques?",
    "Mathematics": r"mathematics|maths?|mathematiques",
    "Physics": r"physics|physique",
    "Computer Science": r"computer science|sciences? informatiques?|(?:etudes?|diplome|formation|stagiaire|stage) en informatique",
    "Data Science": r"data science|sciences? des donnees",
    "Data Engineering": r"data engineering|ingenierie des donnees",
    "Machine Learning": r"machine learning|apprentissage (?:automatique|machine)",
    "Geographic Information Systems (GIS)": r"geographic information systems?|systemes? d'information geographique|gis",
    "Remote Sensing": r"remote sensing|teledetection",
    "Applied Science": r"applied sciences?|sciences? appliquees?",
    "Business Development": r"business development|developpement (?:des affaires|commercial)",
    "Business": r"business (?:administration|management|disciplines?)|commerce|administration des affaires",
    "Finance": r"finance|finances",
    "Accounting": r"accounting|comptabilite",
    "Economics": r"economics|sciences? economiques?",
    "Human Resources": r"human resources|ressources humaines",
    "Supply Chain": r"supply chain(?: management)?|chaine d'approvisionnement",
    "Operations Management": r"operations management|gestion des operations",
    "Information Technology": r"information technology|technologies? de l'information",
    "Communications": r"communications? (?:degree|program|intern)|etudes en communications?|communications? organisationnelles?",
    "Marketing": r"marketing|mercatique",
    "Law": r"law (?:student|degree|intern)|etudes en droit|droit",
}
FIELD_PATTERNS = {
    label: re.compile(rf"\b(?:{pattern})\b") for label, pattern in FIELDS.items()
}
ENGINEERING_ALIASES = {
    "mechanical": "Mechanical Engineering", "mecanique": "Mechanical Engineering",
    "electrical": "Electrical Engineering", "electrique": "Electrical Engineering",
    "aerospace": "Aerospace Engineering", "aeronautical": "Aerospace Engineering",
    "aerospatial": "Aerospace Engineering", "aerospatiale": "Aerospace Engineering",
    "aeronautique": "Aerospace Engineering", "computer": "Computer Engineering",
    "informatique": "Computer Engineering", "software": "Software Engineering",
    "logiciel": "Software Engineering", "industrial": "Industrial Engineering",
    "industriel": "Industrial Engineering", "systems": "Systems Engineering",
    "materials": "Materials", "chemical": "Chemical Engineering", "chimique": "Chemical Engineering",
    "civil": "Civil Engineering", "manufacturing": "Manufacturing Engineering",
    "manufacturier": "Manufacturing Engineering", "quality": "Quality Engineering",
}
SPECIALTIES = "|".join(ENGINEERING_ALIASES)
SEPARATOR = r"(?:\s*[,/&]\s*(?:(?:and|or|et|ou)\s+)?|\s+(?:and|or|et|ou)\s+)"
SHARED_ENGINEERING = re.compile(
    rf"\b(?:(?:{SPECIALTIES})(?:{SEPARATOR}(?:{SPECIALTIES}))+\s+engineering|"
    rf"genies?\s+(?:{SPECIALTIES})(?:{SEPARATOR}(?:{SPECIALTIES}))+)\b"
)
SPECIALTY_PATTERN = re.compile(rf"\b(?:{SPECIALTIES})\b")
DUTY_FIELDS = {
    "Electrical Engineering": re.compile(
        r"\b(?:design|develop|test|validate|concevoir|developper|tester)\w*\b[^.;]{0,60}"
        r"\b(?:circuits?|circuit boards?|pcbs?|cartes electroniques?|circuits? imprimes?)\b"
    ),
    "Mechanical Engineering": re.compile(
        r"\b(?:design|develop|test|validate|concevoir|developper|tester)\w*\b[^.;]{0,60}"
        r"\b(?:mechanical assemblies|mechanical components|mecanismes|composants mecaniques)\b"
    ),
    "Software Engineering": re.compile(
        r"(?:^|[.!?]\s+|\b(?:will|to|and|assist in|responsible for)\s+)"
        r"(?:design|build|develop|maintain|implement|concevoir|developper|maintenir)(?:s|ing|ed)?\b[^.;]{0,55}"
        r"\b(?:software|backend services|applications logicielles|logiciels?)\b"
    ),
}
SOFTWARE_DEVELOPMENT = re.compile(r"\b(?:software develop(?:er|ment)|developpement logiciel)\b")
GENERAL_ENGINEERING = re.compile(r"\b(?:engineering|genie)\b")
RESPONSIBILITIES = re.compile(
    r"^(?:\d+\.\s*)?(?:[•*–-]\s*)?(?:what (?:you.ll do|you will (?:do|be doing))|"
    r"(?:your |key |core |primary |main )?(?:responsibilities|duties)|"
    r"(?:principales? )?(?:responsabilites|taches|missions)|ce que vous ferez)\b"
)
QUALIFICATION_HEADING = re.compile(
    r"^(?:[•*–-]\s*)?(?:qualifications?|(?:minimum |preferred |required )?requirements?|"
    r"(?:required |preferred )?skills|education|what (?:you.ll bring|we.re looking for)|"
    r"what .+ expects from you|who you are|exigences|profil recherche|formation|prerequis)\b"
)
OTHER_HEADING = re.compile(
    r"^(?:about|benefits|compensation|our (?:company|team|mission)|what (?:we offer|to expect)|"
    r"a propos|avantages|remuneration|a propos de nous)\b"
)
ACADEMIC_FIELD = re.compile(
    r"\b(?:degree|diploma|student(?:s)? in|enrolled|pursuing|fields? of study|major(?:ing)? in|"
    r"(?:applicants|candidates|students) (?:from|in|studying)|background in|diplome|baccalaureat|"
    r"inscri[tp]\w*|etudes? en|formation en|domaines? d.etudes)\b"
)
DUTY = re.compile(
    r"^(?:[•*–-]\s*)?(?:(?:you (?:will|ll) |the (?:intern|student) will |vous )?"
    r"(?:design|develop|analy[sz]e|assist|build|implement|conduct|support|maintain|test|validate|"
    r"collaborate|research|gain|contribute|concevoir|developper|analyser|participer|soutenir|tester)\b)"
    r"|\b(?:you(?:'ll| will)|your role|the intern will|vous (?:allez|contribuerez|travaillerez))\b"
)


def field_mentions(text, kind):
    normalized = fold(text)
    matches = [
        (match.start(), label) for label, pattern in FIELD_PATTERNS.items()
        if (match := pattern.search(normalized))
    ]
    for phrase in SHARED_ENGINEERING.finditer(normalized):
        matches.extend(
            (item.start(), ENGINEERING_ALIASES[item[0]])
            for item in SPECIALTY_PATTERN.finditer(normalized, phrase.start(), phrase.end())
        )
    if kind == "responsibilities":
        matches.extend(
            (match.start(), label) for label, pattern in DUTY_FIELDS.items()
            if (match := pattern.search(normalized))
        )
    academic = kind == "qualifications" and ACADEMIC_FIELD.search(normalized)
    if kind != "qualifications" or academic:
        if match := SOFTWARE_DEVELOPMENT.search(normalized):
            matches.append((match.start(), "Software Engineering"))
    if academic and (match := GENERAL_ENGINEERING.search(normalized)):
        matches.append((match.start(), "Engineering"))
    if any(label != "Engineering" and label.endswith("Engineering") for _, label in matches):
        matches = [(position, label) for position, label in matches if label != "Engineering"]
    return dict.fromkeys(label for _, label in sorted(matches))


def discipline_evidence(title, lines, qualification_lines, url):
    """Keep one directly supporting excerpt per field and evidence type."""
    by_field = {}
    qualifications = {compact(line) for line in qualification_lines}

    def record(text, kind):
        for label in field_mentions(text, kind):
            excerpts = by_field.setdefault(label, {})
            excerpts.setdefault(kind, {"text": text, "kind": kind, "url": url})

    record(title, "title")
    section = None
    for text in lines:
        normalized = fold(text)
        if len(text) < 90 and RESPONSIBILITIES.search(normalized):
            section = "responsibilities"
            continue
        if len(text) < 90 and QUALIFICATION_HEADING.search(normalized) and not ACADEMIC_FIELD.search(normalized):
            section = "qualifications"
            continue
        if len(text) < 90 and OTHER_HEADING.search(normalized):
            section = None
            continue
        if text in qualifications or ACADEMIC_FIELD.search(normalized) or section == "qualifications":
            record(text, "qualifications")
        elif section == "responsibilities" or DUTY.search(normalized):
            record(text, "responsibilities")
    # Some Lever qualification lists are presented separately from the main posting body.
    for text in qualification_lines:
        record(compact(text), "qualifications")
    return {label: list(excerpts.values()) for label, excerpts in by_field.items()}

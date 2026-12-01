"""Extract supported facts from English and French posting evidence."""

import re
from dataclasses import dataclass
from datetime import date

from .disciplines import PROGRAMS, discipline_evidence
from .text import compact, fold

PLACEMENT = re.compile(r"\b(?:intern(?:ship)?s?|co[ -]?op|stagiaires?|work[ -]term|student placement|placement etudiant)\b")
STAGE_TITLE = re.compile(
    r"^stages?(?=\s*[,:(–-]|\s+(?:hiver|printemps|ete|automne)\b|$)|"
    r"\b(?:(?:de|en) stages?|stage (?:en|chez|de |d'))\b"
)
PLACEMENT_DESCRIPTION = re.compile(
    r"\b(?:this (?:role|position|opportunity) is|this is|we(?: are|'re)? (?:looking|seeking|hiring)(?: for)?)"
    r"\s+(?:an? )?(?:paid |unpaid )?(?:intern(?:ship)?|co[ -]?op|student placement)\b|"
    r"\b(?:il s'agit d'|ce poste est |nous (?:recherchons|recrutons) )(?:une? )?"
    r"(?:stage|stagiaire|placement etudiant)\b"
)
PROGRAM_ONLY = re.compile(
    r"^(?:(?:summer|winter|spring|fall|student) )?(?:internships?|co[ -]?op|student placement)"
    r"(?: (?:and|&) (?:internships?|co[ -]?op))? (?:program(?:me)?|opportunit(?:y|ies))"
    r"(?:\s*[(-]?20\d{2}\)?)?$|^programme (?:de stages?|coop)\b"
)
NON_VACANCY = re.compile(
    r"\b(?:talent (?:pool|community|network|pipeline)|future opportunit\w+|expression of interest|"
    r"candidatures? spontanees?|banque de candidatures|bassin de (?:talents|candidatures)|"
    r"scholarship|bourses? d.etudes|(?:new|recent) grad(?:uate)?s? (?:program|role)|"
    r"programme (?:pour|de) (?:les )?(?:nouveaux|jeunes) diplomes)\b"
)
CLOSED = re.compile(
    r"\b(?:no longer (?:accepting|available|open|active|being advertised)|(?:applications|posting|position|job|vacancy) "
    r"(?:is |are |has been |have been )?(?:closed|filled|expired|unavailable|not found)|"
    r"applications? (?:are|is) no longer (?:being )?accepted|this (?:role|position|posting|job) has expired|"
    r"(?:candidatures?|offre(?: d.emploi)?|poste|affichage|periode de candidature) "
    r"(?:est |sont |a ete |a )?(?:fermee?s?|comblee?s?|expiree?s?|pourvu[e]?s?|terminee?s?)|"
    r"(?:n.accepte|n.acceptons|n.acceptent|ne recevons) plus (?:de |les )?candidatures|"
    r"(?:n.est|ne sont) plus (?:disponible|acceptee?|ouvert|actif|active)e?s?)\b"
)
PROVINCES = {
    "AB": "alberta|alb", "BC": "british columbia|colombie britannique|c b|cb", "MB": "manitoba|man",
    "NB": "new brunswick|nouveau brunswick|n b", "NL": "newfoundland(?: and labrador)?|terre neuve(?: et labrador)?|t n l|tnl",
    "NT": "northwest territories|territoires du nord ouest|nwt|t n o|tno", "NS": "nova scotia|nouvelle ecosse|n s|n e",
    "NU": "nunavut", "ON": "ontario|ont", "PE": "prince edward island|ile du prince edouard|pei|p e i|i p e|ipe",
    "QC": "quebec|pq|que", "SK": "saskatchewan|sask", "YT": "yukon(?: territory)?|territoire du yukon|y t",
}
REGION_CODES = {
    alias: code for code, aliases in PROVINCES.items() for alias in [code.lower(), *aliases.split("|")]
}
REGION_PATTERN = "|".join(f"{code.lower()}|{aliases}" for code, aliases in PROVINCES.items())
CANADIAN_CITIES = {
    "vancouver": "BC", "victoria": "BC", "kelowna": "BC", "abbotsford": "BC", "richmond": "BC",
    "edmonton": "AB", "calgary": "AB", "lethbridge": "AB", "saskatoon": "SK", "regina": "SK",
    "moose jaw": "SK", "winnipeg": "MB", "toronto": "ON", "ottawa": "ON", "markham": "ON",
    "mississauga": "ON", "london": "ON", "hamilton": "ON", "montreal": "QC", "quebec": "QC",
    "mirabel": "QC", "dorval": "QC", "longueuil": "QC", "moncton": "NB", "fredericton": "NB",
    "halifax": "NS", "dartmouth": "NS", "charlottetown": "PE", "summerside": "PE",
    "st john's": "NL", "whitehorse": "YT", "yellowknife": "NT", "iqaluit": "NU",
}
REMOTE = r"\b(?:remote|teletravail|a distance)\b"
CANADA = r"(?:canada|can)"
FOREIGN_SCOPE = r"\b(?:us|usa|united states|etats unis|uk|united kingdom|nz|new zealand|california)\b"
FOREIGN_REGION = re.compile(
    r"\b(?:us|usa|united states|etats unis|uk|united kingdom|nz|new zealand|"
    r"germany|allemagne|france|australia|australie|india|inde|ireland|irlande)\b"
)
US_STATES = frozenset(
    "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt "
    "ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split()
)
REMOTE_CANADA = re.compile(
    r"\b(?:remote (?:work )?(?:from|within|in|anywhere in)|teletravail (?:depuis|au|partout au)|"
    r"a distance (?:depuis|au|partout au)|(?:work|performed) remotely (?:from|within|in)) canada\b|"
    r"\b(?:based|reside|located|live) in canada\b[^.;]*" + REMOTE +
    r"|" + REMOTE + r"[^.;]*(?:\b(?:open to|available to|candidates in)\b[^.;]*\bcanada\b|"
    r"\bcanada[- ]based\b|\bacross canada\b)"
)
REMOTE_DENIED = re.compile(
    r"\b(?:not|no|cannot|can't|unable|unavailable|impossible|interdit)\b[^.;]{0,40}" + REMOTE +
    r"|\bcanada\b[^.;]{0,20}\b(?:excluded|ineligible|not eligible|exclu[e]?)\b"
)
REMOTE_LOCATION = re.compile(
    rf"^{REMOTE}(?:\s+only)?[\s,:(–—-]+(?P<scope>.+?)\s*\)?$|"
    rf"^(?P<before>.+?)[\s,:(–—-]+{REMOTE}\)?$"
)
REMOTE_COUNTRIES = re.compile(r"\s*(?:[,/&]|\b(?:and|et|or|ou)\b)\s*")
LOCATION_SEPARATOR = re.compile(
    rf"(?:[;|\n]+|\s*/\s*|\s+(?:or|ou)\s+)(?![^()]*\))|"
    rf"\s+(?:and|et|[–—])\s+(?=[^,;]+,\s*(?:{REGION_PATTERN})\b)", re.I
)
COMMA_LOCATIONS = re.compile(rf",\s*(?=[^,;]+,\s*(?:{REGION_PATTERN})\b)", re.I)
PROVINCIAL_ADDRESS = re.compile(
    rf"^(?:(?:{CANADA})[, -]+)?(?P<city>[^,]+?)[, ]+"
    rf"(?P<region>{REGION_PATTERN})(?:\s*,?\s*(?:{CANADA}|ca))?"
    r"(?:\s*,?\s*[a-z]\d[a-z] ?\d[a-z]\d)?$"
)

MONTHS = (
    "january|janvier|jan", "february|fevrier|feb", "march|mars|mar",
    "april|avril|apr", "may|mai", "june|juin|jun", "july|juillet|jul",
    "august|aout|aug", "september|septembre|sep|sept", "october|octobre|oct",
    "november|novembre|nov", "december|decembre|dec",
)
MONTH_NAME = "|".join(MONTHS)
MONTH_NUMBERS = {name: n for n, names in enumerate(MONTHS, 1) for name in names.split("|")}
SEASONS = {
    "winter": "Winter", "hiver": "Winter", "spring": "Spring", "printemps": "Spring",
    "summer": "Summer", "ete": "Summer", "fall": "Fall", "autumn": "Fall", "automne": "Fall",
}
SEASON = r"\b(" + "|".join(SEASONS) + r")(?:\s*(?:/|[-&]|and(?:/or)?|or|et|ou)\s*(" + "|".join(SEASONS) + r"))?\b(?:[,\s]+(20\d{2}))?"
STUDENT_TERM = re.compile(
    r"^(?:we(?: are|'re) )?(?:seeking|hiring|recruiting|looking for|this (?:role |position )?is)\b"
    r"[^.;!?]{0,70}\b(?:winter|spring|summer|fall) student\b"
)
START_MONTH = re.compile(rf"\b({MONTH_NAME})\.?\s+(?:\d{{1,2}}(?:st|nd|rd|th)?,?\s+)?(20\d{{2}})\b")
START_MONTH_NO_YEAR = re.compile(rf"\b({MONTH_NAME})\b(?:\s+\d{{1,2}}(?:st|nd|rd|th)?)?(?=\s*[.,;)]|\s*$)")
START_ISO = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
TERM_LABEL = re.compile(
    r"^(?:target |estimated |anticipated |tentative |expected |preferred )?"
    r"(?:(?:internship |placement |work |co[ -]?op )?"
    r"(?:start date|start(?=\s*[:–-]|$)|starts?(?=\s+(?:on|in|as soon as)\b)|"
    r"term(?: dates?)?(?=\s*[:–-]|$)|work term|work season|season(?=\s*[:–-]|$))"
    r"|date (?:de |du )?debut|debut (?:du stage|du mandat|prevu)|session (?:du stage|de travail))\b"
)
ROLE_START = re.compile(
    r"\b(?:position|role|internship|placement|work term|co[ -]?op|stage|mandat)\b\s*[,–—]?\s*"
    r"(?:(?:will |would |can |is (?:expected|scheduled|set) to |should |tentatively |devrait |va ))*"
    r"\b(?:starts?|starting|begins?|beginning|commences?|commencing|debute(?:ra)?|debutant|commence(?:ra)?|commencant)\b"
)
DATE_DURING_HIRING = re.compile(
    r"\b(?:posted|date posted|posting date|published|date de publication|affiche le|"
    r"applications? (?:open|close|due)|interviews? (?:start|begin)|entrevues? (?:debutent|commencent))\b"
)
DURATION = re.compile(r"\b(?:\d+\s*(?:-|–|—|to|a)\s*)?\d+\s*[- ]?\s*(?:months?|weeks?|years?|mois|semaines?|ans?|annees?)\b")
DEADLINE_LABEL = re.compile(
    r"\b(?:application (?:deadline|closing date|close date|end date)|valid through|"
    r"(?:closing date|deadline)\s*(?=[:–-])|apply (?:no later than|by|before)|"
    r"applications? (?:close|due)(?: on)?|date (?:limite|de cloture)(?: de (?:candidature|l.offre|l.affichage))?|"
    r"postuler (?:au plus tard le|avant le)|(?:fin|cloture) de l.affichage)\s*[:–-]?\s*(?:le |on )?"
)
UNPAID = re.compile(
    r"\b(?:unpaid (?:\d+[- ]month )?(?:internship|placement|position|role|work term|co[ -]?op)|"
    r"(?:internship|placement|position|role|work term|co[ -]?op) (?:is )?unpaid|"
    r"(?:this is |it is )?(?:an? )?non[ -]remunere[e]?|stage (?:est )?(?:non remunere|benevole)|"
    r"(?:internship|placement|position|stage) (?:is )?(?:uncompensated|sans remuneration)|"
    r"(?:volunteer|benevole) (?:internship|placement|position|stage)|"
    r"no (?:pay|wages?|stipend|compensation|remuneration) (?:is |will be )?(?:provided|offered))\b"
)
PAID = re.compile(
    r"\b(?:paid (?:\d+[- ]month )?(?:internship|placement|position|role|work term|co[ -]?op)|"
    r"(?:internship|placement|position|role|work term|co[ -]?op|this is) (?:is |a )?paid\b(?! (?:leave|time|holiday))|"
    r"(?:stage|poste|placement) (?:est )?remunere[e]?|remuneration (?:offerte|prevue|selon)|"
    r"(?:applicable )?base salary (?:will|is|for this (?:position|role))|"
    r"(?:vous (?:recevrez|toucherez)|nous offrons) (?:un |une )?(?:salaire|remuneration|allocation)|"
    r"(?:we offer|(?:interns?|students?|you) (?:will |are paid )?(?:receive|earn)) (?:an? )?(?:competitive )?(?:salary|wage|stipend)|"
    r"(?:salary|pay|compensation|wage|stipend|salaire|remuneration|allocation|taux horaire)\s*[:]\s*(?:competitive|competiti[fv]|selon|to be determined|tbd))"
)
MONEY = (
    r"(?:(?:(?:CAD|USD)\s*\$?|C\$|US\$|\$)\s*\d[\d.,]*(?: \d{3})*"
    r"|\d[\d.,]*(?: \d{3})*\s*(?:\$|CAD|USD))"
)
PAY_UNIT = r"(?:/|per |par |an? )\s*(?:heure|hour|hr|week|semaine|month|mois|year|annum|année|an|h)\b"
AMOUNT = re.compile(
    rf"{MONEY}(?:(?:\s*(?:CAD|USD))?\s*(?:-|–|—|to|à)\s*(?:{MONEY}|\d[\d.,]*))?"
    rf"(?:\s*(?:CAD|USD))?(?:\s*(?:{PAY_UNIT}))?",
    re.I,
)
PAY_LABEL = re.compile(r"\b(?:salar\w+|salaire|wages?|pay|compensation|hourly rate|stipend|taux horaire|remuneration|allocation)\b")
PAY_HEADING = re.compile(
    r"^(?:base |annual |hourly |weekly |monthly )?(?:pay|salary|wage|compensation) (?:range|rate)"
    r"(?:\s*\([^)]*\))?\s*:?$|^(?:taux horaire|echelle salariale|fourchette salariale)\s*:?$"
)
QUALIFICATIONS = re.compile(
    r"\b(?:requirements?|qualifications?|eligibility|education|required skills|what you.ll bring|"
    r"what we(?:.re| are) looking for|how to thrive|prerequis|exigences|admissibilite|profil recherche|"
    r"formation requise|ce que nous recherchons)\b"
)
ACADEMIC_LINE = re.compile(
    r"\b(?:enrolled|enrollment|pursuing|stud(?:ent|ies|ying)|degree|diploma|major|program|"
    r"inscri[tp]\w*|etudiant\w*|etudes|diplome|baccalaureat|formation)\b"
)
UNDERGRAD = r"\b(?:undergraduate|bachelor(?:'s)?|baccalaureat|premier cycle|1er cycle)\b"
OTHER_LEVEL = r"\b(?:graduate (?:degree|student|program|level)|postgraduate|master(?:'s)?|ph\.?d\.?|doctorat|maitrise|cegep|college diploma|dec|deuxieme cycle|troisieme cycle)\b"
RETURN = r"\b(?:return(?:ing)? to (?:school|studies|(?:your|their) (?:studies|program)|university|college|classes)|retour (?:aux etudes|a l.ecole)|retourn\w* (?:aux etudes|a l.ecole)|reprendr\w* (?:ses|vos|leurs) etudes)\b"
AFTER = r"\b(?:after(?:wards?)?|following|upon completion|once .* ends|apres|a la fin|a l.issue)\b"
OPTIONAL = r"\b(?:not required|need not|not need to|not necessary|no (?:requirement|need) to|optional|preferred|an asset|not mandatory|pas (?:obligatoire|requis|necessaire)|facultati\w+|un atout|non requis)\b"
EXTENSION = re.compile(
    r"\b(?:(?:possib\w+|option|opportunit\w+|potential|eligible|available)\s+(?:to |of |for |d[ ']|de |une |an? )*"
    r"(?:extend|extension|prolongation|prolonger|renewal|renouvellement)|"
    r"(?:may|can|could) be (?:extended|renewed)|(?:extension|prolongation|renouvellement) "
    r"(?:is |est )?(?:possible|available)|(?:peut|pourra) etre (?:prolonge|renouvele)e?)\b"
)
CLEARANCE = re.compile(
    r"\b(?:security clearance|security status|reliability status|enhanced reliability|secret clearance|"
    r"cote (?:de securite|de fiabilite|secret|tres secret)|habilitation de securite|autorisation de securite)\b"
)
SEMESTERS = re.compile(
    r"\b(?:(?:at least|a minimum of|minimum(?: de)?|au moins)\s+(?:completed?\s+)?(\d+)"
    r"\s+(?:completed\s+)?(?:semesters?|semestres?|sessions?)|"
    r"(?:completed?|achev\w*|termine\w*|reussi\w*)\s+(?:at least |a minimum of |au moins )?(\d+)\s+"
    r"(?:semesters?|semestres?|sessions?)|"
    r"(\d+)\s+(?:semesters?|semestres?|sessions?)\s+(?:completed|completes?|reussis?|terminees?)\b)"
)
STANDING = re.compile(
    r"\b(?:first|second|third|fourth|fifth|[1-5](?:st|nd|rd|th))[- ]year\b|"
    r"\b(?:premiere|deuxieme|troisieme|quatrieme|cinquieme|[1-5](?:re|e|eme))\s+annee\b"
)


def is_placement(title, commitment="", description=""):
    normalized = fold(title)
    return bool(
        not NON_VACANCY.search(normalized)
        and not PROGRAM_ONLY.search(normalized)
        and (
            PLACEMENT.search(fold(f"{title} {commitment}"))
            or STAGE_TITLE.search(normalized)
            or fold(commitment) in ("stage", "stages")
            or PLACEMENT_DESCRIPTION.search(fold(description))
        )
    )


@dataclass(frozen=True)
class Geography:
    locations: tuple[str, ...] = ()
    regions: tuple[str, ...] = ()
    review_reason: str | None = None
    outside_canada: bool = False


def foreign_location(label):
    text = fold(label).replace(".", "")
    city, separator, region = text.partition(",")
    scope = region if separator else city
    if FOREIGN_REGION.search(scope):
        return True
    state = re.fullmatch(r"\s*([a-z]{2})(?:\s+\d{5}(?:-\d{4})?)?\s*", region)
    return bool(state and state[1] in US_STATES and city.strip() not in CANADIAN_CITIES)


def region_code(name):
    return REGION_CODES.get(name) or next(
        (code for code, aliases in PROVINCES.items() if re.fullmatch(aliases, name)), None
    )


def canadian_location(locations, country, workplace, lines):
    cities = {}
    city_keys = set()
    remote_scope = False
    province_only = set()
    remote_posting = fold(workplace or "") == "remote"
    has_remote = remote_posting
    canadian_country = fold(country or "") in {"ca", "can", "canada"}
    # Use an advertised location or a location-labelled line, never a footer address.
    locations = [*locations, *(
        line.split(":", 1)[1].strip() for line in lines
        if re.match(r"^(?:work location|job location|location|lieu de travail|emplacement)\s*:", fold(line))
    )]
    options = []
    for location in locations:
        for option in (part for group in LOCATION_SEPARATOR.split(location) for part in COMMA_LOCATIONS.split(group)):
            if not option.strip():
                continue
            options.append(option.strip())
            remote_label = fold(option.strip()).replace(".", "")
            has_remote |= bool(re.search(REMOTE, remote_label))
            if remote := REMOTE_LOCATION.fullmatch(remote_label):
                scope = (remote["scope"] or remote["before"]).strip(" ,").removesuffix(" only")
                scope = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", scope)
                remote_countries = REMOTE_COUNTRIES.split(scope)
                if any(re.fullmatch(CANADA, place) for place in remote_countries) and all(
                    re.fullmatch(rf"{CANADA}|us|usa|united states|etats unis|uk|united kingdom", place)
                    for place in remote_countries
                ):
                    remote_scope = True
                    continue
                if code := region_code(scope):
                    cities[f"Remote – {code}"] = code
                    continue
            if REMOTE_CANADA.search(remote_label) and not REMOTE_DENIED.search(remote_label):
                remote_scope = True
                continue
            label = re.sub(r"\((?:remote|hybrid|on.?site|teletravail|hybride)\)", "", option, flags=re.I).strip()
            label = re.sub(rf"\s*\(([^()]*)\)(?=\s*(?:,\s*{CANADA})?$)", r", \1", label, flags=re.I)
            label = re.sub(rf"\s+[–—]\s+(?=(?:{REGION_PATTERN})\b)", ", ", label, flags=re.I)
            label = re.sub(r"\s*,\s*(?:province of|province (?:de|du))\s+", ", ", label, flags=re.I)
            # Preserve offsets when extracting unpunctuated city/region pairs such as "St. John's NL".
            normalized = re.sub(r"\.(?=\s|$)", " ", fold(label))
            normalized = normalized.replace(".", "")
            normalized = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", normalized)
            normalized = compact(normalized)
            scope = normalized.split(",")[-1].strip()
            if re.search(FOREIGN_SCOPE, scope):
                continue
            address = PROVINCIAL_ADDRESS.fullmatch(normalized)
            province_label = None
            if address:
                province = address["region"]
                code = region_code(province)
                parts = [piece.strip() for piece in label.split(",")]
                if re.fullmatch(CANADA, fold(parts[0])):
                    parts.pop(0)
                if len(parts) > 1:
                    city, province_label = parts[:2]
                    if not re.fullmatch(REGION_PATTERN, fold(province_label).replace(".", "").replace("-", " ")):
                        province_label = None
                else:
                    city = re.sub(rf"\s+(?:{REGION_PATTERN})(?:\s+(?:{CANADA}|ca))?(?:\s+[a-z]\d[a-z] ?\d[a-z]\d)?$",
                                  "", label, flags=re.I).strip(" ,")
                    if city == label:
                        city = label[:address.end("city")].strip(" ,")
            else:
                name = re.sub(rf"(?:^|[, –—-]+){CANADA}$", "", normalized).strip()
                name = re.sub(rf"^{CANADA}\s*[,–—-]\s*", "", name).strip()
                has_country = name != normalized
                if re.fullmatch(CANADA, normalized):
                    if remote_posting:
                        remote_scope = True
                    else:
                        cities.setdefault("Canada", None)
                    continue
                if (province := region_code(name)) and (len(name) > 2 or has_country or canadian_country):
                    province_only.add(province)
                    continue
                code = CANADIAN_CITIES.get(name) if has_country or (canadian_country and len(locations) == 1) else None
                if not (code or (has_country and name and not re.search(REMOTE, remote_label))):
                    continue
                city = re.split(rf"[, –—-]+{CANADA}$", label, flags=re.I)[0]
                city = re.sub(rf"^{CANADA}\s*[,–—-]\s*", "", city, flags=re.I)
            place_key = (fold(city), code)
            if city and place_key not in city_keys:
                city_keys.add(place_key)
                cities[f"{city}, {province_label or code or 'Canada'}"] = code
    for line in lines:
        normalized = fold(line)
        based_in_canada = has_remote and re.search(
            r"\b(?:must (?:be (?:based|located)|live|reside) in canada|doivent (?:resider|etre bases) au canada)\b",
            normalized,
        )
        if not REMOTE_DENIED.search(normalized) and (
            REMOTE_CANADA.search(normalized) or based_in_canada
        ):
            remote_scope = True
    if remote_scope:
        cities["Remote – Canada"] = "Remote – Canada"
    for code in sorted(province_only - set(cities.values())):
        cities[code] = code
    if len(cities) > 1:
        cities.pop("Canada", None)
    if cities:
        return Geography(tuple(cities), tuple(dict.fromkeys(code or "Canada – province unspecified" for code in cities.values())))
    if options and all(foreign_location(option) for option in options):
        return Geography(outside_canada=True)
    if has_remote:
        return Geography(review_reason="Remote work is advertised, but Canada eligibility is unconfirmed")
    if country and country.upper() in {"US", "NZ", "GB", "AU", "FR", "DE", "IN", "IE", "JP", "MX"}:
        return Geography(outside_canada=True)
    return Geography(review_reason="Canadian work location is unconfirmed")


def parse_deadline(lines):
    for line in lines:
        label = DEADLINE_LABEL.search(fold(line))
        if not label:
            continue
        text = fold(line[label.end():]).lstrip()
        iso = re.match(r"(20\d{2}-\d{2}-\d{2})(?=\b|T)", text)
        month_first = re.match(rf"({MONTH_NAME})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d{{2}})\b", text)
        day_first = re.match(rf"(\d{{1,2}})(?:er)?\s+({MONTH_NAME})\.?\s+(20\d{{2}})\b", text)
        try:
            if iso:
                return date.fromisoformat(iso[1])
            if month_first:
                month, day, year = month_first.groups()
                return date(int(year), MONTH_NUMBERS[month], int(day))
            if day_first:
                day, month, year = day_first.groups()
                return date(int(year), MONTH_NUMBERS[month], int(day))
        except ValueError:
            continue
    return None


def work_term(title, lines):
    texts = [fold(title), *(fold(line) for line in lines)]
    title_year = re.search(r"\((20\d{2})\)\s*$", texts[0])
    season_only = None
    start_term = None
    for index, text in enumerate(texts):
        if DATE_DURING_HIRING.search(text) or DEADLINE_LABEL.search(text):
            continue
        month = START_MONTH.search(text)
        month_before_start = (
            month and (index == 0 or not text[:month.start()].strip("•*- "))
            and re.match(r"\s+(?:start|debut)\b", text[month.end():])
        )
        under_term_heading = index > 1 and TERM_LABEL.fullmatch(texts[index - 1].strip(" :–-"))
        explicit_start = TERM_LABEL.search(text) or ROLE_START.search(text) or month_before_start or under_term_heading
        season = re.search(SEASON, text)
        title_season = season and index == 0 and (
            season[3] or text[:season.start()].rstrip().endswith("(")
            or not text[season.end():].strip(" -–—/,:)")
            or re.match(r"\s+(?:intern(?:ship)?|stage|stagiaire|co[ -]?op)\b", text[season.end():])
            or (not text[:season.start()].strip() and season[1] in {"winter", "summer", "hiver", "ete"})
        )
        if season and (
            title_season or explicit_start or STUDENT_TERM.search(text)
            or re.search(r"\b(?:internship|work term|stage|co[ -]?op|student placement)\b",
                         text[max(0, season.start() - 24):season.end() + 24])
            and re.search(r"\b(?:this|for the|scheduled for|in the|during|pour|durant|stage d')\b", text)
        ):
            first, second, year = season.groups()
            label = "/".join(dict.fromkeys(SEASONS[name] for name in (first, second) if name))
            if year:
                return f"{label} {year}"
            season_only = season_only or label
        if start_term or not (explicit_start or (index == 0 and month and text[:month.start()].rstrip().endswith("("))):
            continue
        if month:
            start_term = (MONTH_NUMBERS[month[1]], month[2])
        elif iso := START_ISO.search(text):
            try:
                start_date = date.fromisoformat(iso[1])
            except ValueError:
                continue
            start_term = (start_date.month, str(start_date.year))
        elif month_without_year := START_MONTH_NO_YEAR.search(text):
            start_term = (MONTH_NUMBERS[month_without_year[1]], None)
    if start_term:
        number, year = start_term
        season_only = season_only or ("Winter", "Summer", "Fall")[(number - 1) // 4]
        return f"{season_only} {year}" if year else season_only
    return f"{season_only} {title_year[1]}" if season_only and title_year else season_only


def compensation(lines, salary_range):
    for line in lines:
        if UNPAID.search(fold(line)):
            return "unpaid", None, line
    if salary_range:
        minimum, maximum = salary_range.get("min"), salary_range.get("max")
        unit, currency = salary_range.get("interval"), salary_range.get("currency")
        if (
            isinstance(minimum, (int, float)) and isinstance(maximum, (int, float))
            and 0 < minimum <= maximum and isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency)
        ):
            amounts = f"{minimum:,.2f}" if minimum == maximum else f"{minimum:,.2f}–{maximum:,.2f}"
            pay = f"{currency} {amounts}" + (f" / {unit}" if unit else "")
            return "paid", pay, pay
    paid_evidence = None
    for index, line in enumerate(lines):
        normalized = fold(line)
        amount = AMOUNT.search(line)
        if amount and not re.search(r"\b(?:tuition|reimbursement|relocation|frais|overtime)\b", normalized):
            standalone = not line[:amount.start()].strip() and not line[amount.end():].strip(" .")
            heading = lines[index - 1] if index and PAY_HEADING.fullmatch(fold(lines[index - 1])) else None
            if PAY_LABEL.search(normalized) or (standalone and (heading or re.search(PAY_UNIT, amount[0], re.I))):
                value = amount[0].strip()
                if not re.search(PAY_UNIT, value, re.I):
                    period = re.search(
                        r"\b(hourly|weekly|monthly|annual|annually|taux horaire|annuel|mensuel)\b",
                        fold(f"{heading or ''} {line}"),
                    )
                    if period:
                        value += " / " + {
                            "hourly": "hour", "weekly": "week", "monthly": "month", "annual": "year",
                            "annually": "year", "taux horaire": "heure", "annuel": "an", "mensuel": "mois",
                        }[period[1]]
                return "paid", value, f"{heading} {line}" if heading else line
        if PAID.search(normalized) and not paid_evidence:
            paid_evidence = line
    if paid_evidence:
        return "paid", "Paid – amount TBD", paid_evidence
    return "unknown", "Not disclosed", None


def duration(title, lines):
    for line in [title, *lines]:
        normalized = fold(line)
        if line == title or re.search(
            r"\b(?:duration|duree|placement length)\b|"
            r"\b(?:internship|stage|placement|work term|co[ -]?op)\b.*\b(?:for|pour|de|of|lasting|lasts)\s+\d|"
            r"\b\d+[- ](?:months?|weeks?)\s+(?:internship|placement|work term|co[ -]?op)\b",
            normalized,
        ):
            match = DURATION.search(normalized)
            if match:
                return line[match.start():match.end()]
    return None


def clearance_requirement(lines):
    for line in lines:
        normalized = fold(line)
        if not CLEARANCE.search(normalized):
            continue
        if re.search(r"\b(?:no (?:government )?security clearance|clearance\s*:?\s*(?:is )?not required|aucune cote|cote .* non requise)\b", normalized):
            return "No"
        named = re.search(r"\b(?:secret|confidential|top secret|fiabilite|reliability|level\s+[1-3IV]+|niveau\s+[1-3IV]+)\b", normalized, re.I)
        if named and re.match(r"^(?:security clearance|cote de securite)\s*:", normalized):
            return line
        if re.search(r"\b(?:required|must|eligible|eligibility|ability|obtain|maintain|hold|possess|subject to|requirement|doit|admissible|obtenir|detenir|conserver|exigee?|requise?)\b", normalized):
            if not named and "eligible" not in normalized and "admissible" not in normalized:
                if not re.search(r"\b(?:already|currently|maintain|hold|possess|detenir|conserver)\b", normalized):
                    return "Required – type not stated"
            return line
    return None


def academic_requirements(lines, qualification_lines, title):
    academic = list(dict.fromkeys([
        *qualification_lines, *(line for line in lines if ACADEMIC_LINE.search(fold(line))),
    ]))
    required = [fold(line) for line in academic if not re.search(OPTIONAL, fold(line))]
    other_level = any(re.search(OTHER_LEVEL, line) for line in required) or bool(
        re.search(r"\b(?:graduate student|master.s|ph\.?d\.?|maitrise|doctorat)\b", fold(title))
    )
    undergraduate = "No" if other_level else None
    if not other_level and any(re.search(UNDERGRAD, line) for line in required):
        undergraduate = "Yes"
    returning = None
    minimum = None
    standing = None
    for line in lines:
        normalized = fold(line)
        if re.search(RETURN, normalized) and re.search(AFTER, normalized):
            if re.search(OPTIONAL, normalized):
                returning = "No"
            elif returning is None:
                returning = "Yes"
        if not re.search(OPTIONAL, normalized):
            semesters = SEMESTERS.search(normalized)
            if semesters and not re.search(r"\b(?:remaining|left|restant\w*|apres|after)\b", normalized):
                minimum = int(next(value for value in semesters.groups() if value))
        if standing is None and STANDING.search(normalized):
            standing = line
    return {
        "undergraduate_required": undergraduate,
        "return_to_school": returning,
        "minimum_semesters": minimum,
        "academic_standing": standing,
    }


REQUIRED_FIELDS = {
    "title": "Position",
    "company": "Hiring company",
    "location": "Canadian work location",
    "work_term": "Work term",
    "disciplines": "Discipline(s)",
}
PLACEHOLDERS = frozenset({
    "", "n/a", "na", "tbd", "unknown", "other", "autre", "none", "not available",
    "not specified", "not disclosed", "non precise", "a determiner",
})
GENERIC_POSITION = re.compile(
    r"^(?:intern(?:ship)?|co[ -]?op(?: student)?|student placement|student|stage|stagiaire|"
    r"placement etudiant|position|title|job|poste)$"
)
GENERIC_COMPANY = frozenset({"company", "employer", "confidential", "entreprise", "employeur", "confidentiel"})
WORK_TERM_VALUE = re.compile(r"^(?:Winter|Spring|Summer|Fall)(?:/(?:Winter|Spring|Summer|Fall))?(?: 20\d{2})?$")


def meaningful_text(value):
    return isinstance(value, str) and fold(compact(value)).strip(" .–—-") not in PLACEHOLDERS


def meaningful_title(value):
    if not meaningful_text(value):
        return False
    role_name = re.sub(SEASON, "", fold(value))
    role_name = re.sub(r"\b20\d{2}\b", "", role_name).strip(" ()–—-,:")
    return bool(role_name not in PLACEHOLDERS and not GENERIC_POSITION.fullmatch(role_name))


def meaningful_company(value):
    return meaningful_text(value) and fold(value.strip()) not in GENERIC_COMPANY


def missing_required_fields(record):
    disciplines = record.get("disciplines")
    location = record.get("location")
    term = record.get("work_term")
    values = {
        "title": meaningful_title(record.get("title")),
        "company": meaningful_company(record.get("company")),
        "location": meaningful_text(location) and bool(
            (location in PROVINCES and location in record.get("regions", []))
            or canadian_location([location], None, None, []).locations
        ),
        "work_term": isinstance(term, str) and WORK_TERM_VALUE.fullmatch(term),
        "disciplines": isinstance(disciplines, list) and bool(disciplines) and all(
            isinstance(label, str) and label in PROGRAMS and record.get("discipline_evidence", {}).get(label)
            for label in disciplines
        ),
    }
    return [field for field in REQUIRED_FIELDS if not values[field]]


def assess(role, source, geography=None, *, placement_confirmed=False):
    lines = [compact(line) for line in role.lines if compact(line)]
    geography = geography or canadian_location(role.locations, role.country, role.workplace, lines)
    if geography.outside_canada or not (placement_confirmed or is_placement(role.title, role.commitment, "\n".join(lines))):
        return None
    employer_wide = source.get("aerospace_evidence_url")
    division = next(
        (value for value in role.divisions if value in source.get("aerospace_divisions", {})), None
    )
    sector = source.get("aerospace_divisions", {}).get(division) or employer_wide
    if not sector:
        return None
    paid_status, pay, evidence = compensation(lines, role.salary_range)
    evidence_url = role.posting_url
    if paid_status == "unknown":
        for policy in source.get("paid_policies", []):
            if role.commitment in policy["commitments"] and set(role.divisions).intersection(policy["divisions"]):
                paid_status, pay, evidence = "paid", "Paid – amount TBD", policy["evidence"]
                evidence_url = policy["url"]
                break
    disciplines = discipline_evidence(role.title, lines, role.qualification_lines, role.posting_url)
    extension = any(EXTENSION.search(fold(line)) and not re.search(OPTIONAL, fold(line)) for line in lines)
    company = next((name for name in (role.company, division, source.get("name")) if meaningful_company(name)), None)
    return {
        "company": company,
        "disciplines": list(disciplines),
        "discipline_evidence": disciplines,
        "aerospace_evidence_url": sector,
        "location": "; ".join(geography.locations) or None,
        "regions": list(geography.regions),
        "review_reason": geography.review_reason,
        "work_term": work_term(role.title, lines),
        "duration": duration(role.title, lines),
        "extension_possible": "Yes" if extension else None,
        "security_clearance": clearance_requirement(lines),
        "paid_status": paid_status,
        "pay": pay,
        "pay_evidence": {"text": evidence, "url": evidence_url} if evidence else None,
        **academic_requirements(lines, role.qualification_lines, role.title),
    }

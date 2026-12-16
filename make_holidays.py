"""Makes the holiday file from the open-source library "holidays" (https://github.com/vacanza/holidays, MIT).

Usage: python make_holidays.py OUTPUT.json [YYYY-MM-DD]
The second value is the day the file is made for; without it, today (UTC) is used.
"""

import datetime
import json
import re
import sys

import holidays

from check_holidays import FORMAT, to_text

# To add a country: add its ISO 3166-1 three-letter code, its two-letter code and its English name here.
# The file uses the three-letter codes. The library is asked by the two-letter code, because some of its own
# three-letter codes are not the ISO ones (Bahrain, Bulgaria and Morocco).
COUNTRIES = {
    "ARE": ("AE", "United Arab Emirates"),
    "AUS": ("AU", "Australia"),
    "AUT": ("AT", "Austria"),
    "BEL": ("BE", "Belgium"),
    "BGR": ("BG", "Bulgaria"),
    "BHR": ("BH", "Bahrain"),
    "BRA": ("BR", "Brazil"),
    "CAN": ("CA", "Canada"),
    "CHE": ("CH", "Switzerland"),
    "CHN": ("CN", "China"),
    "CZE": ("CZ", "Czechia"),
    "DEU": ("DE", "Germany"),
    "DNK": ("DK", "Denmark"),
    "EGY": ("EG", "Egypt"),
    "ESP": ("ES", "Spain"),
    "FIN": ("FI", "Finland"),
    "FRA": ("FR", "France"),
    "GBR": ("GB", "United Kingdom"),
    "GRC": ("GR", "Greece"),
    "HKG": ("HK", "Hong Kong"),
    "HRV": ("HR", "Croatia"),
    "HUN": ("HU", "Hungary"),
    "IDN": ("ID", "Indonesia"),
    "IND": ("IN", "India"),
    "IRL": ("IE", "Ireland"),
    "ITA": ("IT", "Italy"),
    "JOR": ("JO", "Jordan"),
    "JPN": ("JP", "Japan"),
    "KOR": ("KR", "South Korea"),
    "KWT": ("KW", "Kuwait"),
    "LBN": ("LB", "Lebanon"),
    "LUX": ("LU", "Luxembourg"),
    "MAR": ("MA", "Morocco"),
    "MEX": ("MX", "Mexico"),
    "MYS": ("MY", "Malaysia"),
    "NLD": ("NL", "Netherlands"),
    "NOR": ("NO", "Norway"),
    "NZL": ("NZ", "New Zealand"),
    "OMN": ("OM", "Oman"),
    "POL": ("PL", "Poland"),
    "PRT": ("PT", "Portugal"),
    "QAT": ("QA", "Qatar"),
    "ROU": ("RO", "Romania"),
    "SAU": ("SA", "Saudi Arabia"),
    "SGP": ("SG", "Singapore"),
    "SVK": ("SK", "Slovakia"),
    "SWE": ("SE", "Sweden"),
    "THA": ("TH", "Thailand"),
    "TUR": ("TR", "Türkiye"),
    "USA": ("US", "United States"),
}

# Countries whose states, provinces or cantons are listed as well.
WITH_STATES = ("AUS", "AUT", "CAN", "CHE", "DEU", "ESP", "GBR", "USA")

# Overseas territories that are no states of the country.
LEFT_OUT = {"USA": {"AS", "GU", "MP", "PR", "UM", "VI"}}

# The library marks moving Islamic holidays as "(estimated)" until they are confirmed, but not in these countries.
# There every Islamic holiday still to come is marked here.
WITHOUT_OWN_MARK = {"SAU", "TUR"}
ISLAMIC = re.compile(r"\b(eid|arafa\w*|ramadan|islamic|sacrifice)\b", re.IGNORECASE)

YEARS_BACK = 1
YEARS_AHEAD = 5


def days_of(code, years, today, state=None):
    """The public holidays of a country or state: {date: [date, name] or [date, name, "estimated"]}."""
    options = {"years": years, "language": "en_US"}

    if state is not None:
        options["subdiv"] = state

    result = {}

    for day, name in holidays.country_holidays(COUNTRIES[code][0], **options).items():
        if day.year not in years:
            continue

        estimated = "estimated" in name.lower() or (
            code in WITHOUT_OWN_MARK and day > today and ISLAMIC.search(name) is not None
        )
        # "Eid al-Fitr (estimated)", "Eid al-Fitr (observed, estimated)" -> the mark is a field of its own.
        clean = re.sub(r"\s*\(estimated\)|,\s*estimated|\bestimated,\s*", "", name, flags=re.IGNORECASE)
        clean = re.sub(r"\s+", " ", clean.replace("; ", " / ")).strip()
        result[day.isoformat()] = [day.isoformat(), clean] + (["estimated"] if estimated else [])

    return result


def state_names(code):
    """{state code: the name used in the country}; a code without a name stands for itself."""
    names = {}
    country = getattr(holidays, COUNTRIES[code][0])

    for name, state in country.subdivisions_aliases.items():
        names.setdefault(state, name)

    return {
        state: names.get(state, state)
        for state in country.subdivisions
        if state not in LEFT_OUT.get(code, set())
    }


def make(today):
    """The whole holiday file as a dictionary."""
    years = range(today.year - YEARS_BACK, today.year + YEARS_AHEAD + 1)
    countries = {}

    for code in sorted(COUNTRIES):
        national = days_of(code, years, today)
        entry = {"name": COUNTRIES[code][1], "days": [national[day] for day in sorted(national)]}

        if code in WITH_STATES:
            entry["states"] = {}

            for state, name in sorted(state_names(code).items()):
                own = days_of(code, years, today, state)
                entry["states"][state] = {
                    "name": name,
                    "add": [own[day] for day in sorted(own) if day not in national],
                    "remove": [day for day in sorted(national) if day not in own],
                }

        countries[code] = entry

    return {
        "fileType": "public-holidays",
        "format": FORMAT,
        "generatedOn": today.isoformat(),
        "source": {"library": "holidays", "version": holidays.__version__, "license": "MIT"},
        "years": {"from": years[0], "to": years[-1]},
        "countries": countries,
    }


if __name__ == "__main__":
    day = (
        datetime.date.fromisoformat(sys.argv[2])
        if len(sys.argv) > 2
        else datetime.datetime.now(datetime.timezone.utc).date()
    )

    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as target:
        target.write(to_text(make(day)))

    print(f"Made {sys.argv[1]} with holidays {holidays.__version__} for {day}.")

"""Checks a new holiday file before it replaces the old one. Uses only Python itself, no library.

Usage: python check_holidays.py NEW.json [OLD.json] [--accept-big-change]
Prints what changed and ends with an error when the new file must not be used.
"""

import datetime
import json
import re
import sys

FORMAT = 1
MARK = "estimated"
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
MAX_BYTES = 1_500_000
# A country has at least this many and at most this many holidays a year.
FEWEST_DAYS, MOST_DAYS = 3, 40
# More changed days than this share of all days both files cover is not a normal week.
BIG_CHANGE = 0.05


def to_text(data):
    """The file as text: one holiday per line, so every change is easy to read."""
    text = json.dumps(data, ensure_ascii=False, indent=1)

    # ["2027-01-01", "New Year's Day"] on one line; a string keeps its own brackets and line ends.
    return re.sub(r'\[\n\s+("\d{4}-\d{2}-\d{2}"),\n\s+("(?:[^"\\]|\\.)*")(?:,\n\s+("estimated"))?\n\s+\]', _one_line, text) + "\n"


def _one_line(match):
    return "[" + ", ".join(part for part in match.groups() if part) + "]"


def _name_is_fine(name):
    return isinstance(name, str) and 0 < len(name) <= 120 and name.isprintable() and not re.search(r"[<>`@]|https?:", name)


def _days_problems(where, days, first, last):
    problems = []
    seen = []

    for entry in days if isinstance(days, list) else [None]:
        if not (isinstance(entry, list) and len(entry) in (2, 3) and all(isinstance(part, str) for part in entry)):
            return [f"{where}: a holiday is not written as date, name and mark"]

        if len(entry) == 3 and entry[2] != MARK:
            problems.append(f"{where}: unknown mark")

        problems += _date_problems(where, entry[0], first, last)

        if not _name_is_fine(entry[1]):
            problems.append(f"{where}: the name on {entry[0]!r} is empty, too long or holds signs that do not belong there")

        seen.append(entry[0])

    if seen != sorted(set(seen)):
        problems.append(f"{where}: days are doubled or not in order")

    return problems


def _date_problems(where, text, first, last):
    if not (isinstance(text, str) and DAY.fullmatch(text)):
        return [f"{where}: {text!r} is not a date"]

    try:
        year = datetime.date.fromisoformat(text).year
    except ValueError:
        return [f"{where}: {text!r} is not a day of the calendar"]

    return [] if first <= year <= last else [f"{where}: {text} lies outside the years of the file"]


def problems_of(data):
    """Everything wrong with one file on its own."""
    try:
        head = (data["fileType"], data["format"], set(data))
        first, last = data["years"]["from"], data["years"]["to"]
        made = datetime.date.fromisoformat(data["generatedOn"])
        source = data["source"]
        countries = data["countries"]
    except (KeyError, TypeError, ValueError):
        return ["The head of the file is not complete."]

    problems = []

    if head != ("public-holidays", FORMAT, {"fileType", "format", "generatedOn", "source", "years", "countries"}):
        problems.append("The head of the file is not as expected.")

    if not (type(first) is int and type(last) is int and first <= made.year <= last and last - first <= 10):
        return problems + ["The years of the file do not fit."]

    if source.get("library") != "holidays" or not re.fullmatch(r"[0-9][0-9A-Za-z.]{0,20}", str(source.get("version"))):
        problems.append("The source is not as expected.")

    if not countries:
        problems.append("The file holds no country.")

    for code, country in countries.items():
        if not re.fullmatch(r"[A-Z]{3}", code) or not _name_is_fine(country.get("name")):
            problems.append(f"{code}: code or name of the country is not valid")

        found = _days_problems(code, country.get("days"), first, last)
        problems += found

        if found:
            continue

        for year in range(first, last + 1):
            count = sum(entry[0].startswith(str(year)) for entry in country["days"])

            if not FEWEST_DAYS <= count <= MOST_DAYS:
                problems.append(f"{code}: {count} holidays in {year}")

        national = {entry[0] for entry in country["days"]}

        for state, own in country.get("states", {}).items():
            where = f"{code}-{state}"

            if not re.fullmatch(r"[A-Za-z0-9ÄÖÜäöüß .\-]{1,40}", state) or not _name_is_fine(own.get("name")):
                problems.append(f"{where}: code or name of the state is not valid")

            problems += _days_problems(where, own.get("add"), first, last)

            if not set(own.get("remove", ["missing"])) <= national:
                problems.append(f"{where}: a removed day is no holiday of the country")

            if national & {entry[0] for entry in own.get("add", []) if isinstance(entry, list) and entry}:
                problems.append(f"{where}: an added day is already a holiday of the country")

    return problems


def all_days(data):
    """{(country or state, day): (name, mark)} with the full list of every state."""
    result = {}

    for code, country in data["countries"].items():
        national = {entry[0]: tuple(entry[1:]) for entry in country["days"]}
        result.update({(code, day): value for day, value in national.items()})

        for state, own in country.get("states", {}).items():
            # Only what differs from the country, so one national change is not counted once per state.
            result.update({(f"{code}-{state}", entry[0]): tuple(entry[1:]) for entry in own["add"]})
            result.update({(f"{code}-{state}", day): ("no holiday here",) for day in own["remove"]})

    return result


def changes_between(old, new):
    """The changed days of the years both files cover, as lines, and the share of all those days they are."""
    first = max(old["years"]["from"], new["years"]["from"])
    last = min(old["years"]["to"], new["years"]["to"])

    def covered(data):
        return {key: value for key, value in all_days(data).items() if first <= int(key[1][:4]) <= last}

    before, after = covered(old), covered(new)
    lines = []
    moved = 0

    for key in sorted(before.keys() | after.keys()):
        if before.get(key) == after.get(key):
            continue

        where = f"{key[0]} {key[1]}"

        if key not in before:
            lines.append(f"+ {where} {' – '.join(after[key])}")
            moved += 1
        elif key not in after:
            lines.append(f"- {where} {' – '.join(before[key])}")
            moved += 1
        else:
            lines.append(f"~ {where} {' – '.join(before[key])} -> {' – '.join(after[key])}")

    return lines, moved / max(len(before), 1)


def problems_against(old, new):
    """What speaks against replacing the old file: something is lost, or too much changed at once."""
    problems = []

    if new["generatedOn"] < old["generatedOn"]:
        problems.append("The new file is older than the one in use.")

    for code, country in old["countries"].items():
        if code not in new["countries"]:
            problems.append(f"{code}: the country is missing in the new file")
            continue

        for state in country.get("states", {}):
            if state not in new["countries"][code].get("states", {}):
                problems.append(f"{code}-{state}: the state is missing in the new file")

    share = changes_between(old, new)[1]

    if share > BIG_CHANGE:
        problems.append(f"{share:.0%} of all days changed at once; at most {BIG_CHANGE:.0%} is normal.")

    return problems


def read(path):
    with open(path, "rb") as source:
        raw = source.read(MAX_BYTES + 1)

    if len(raw) > MAX_BYTES:
        raise ValueError("The file is too large.")

    return json.loads(raw.decode("utf-8"))


def main(arguments):
    accept = "--accept-big-change" in arguments
    paths = [argument for argument in arguments if not argument.startswith("--")]

    try:
        new = read(paths[0])
    except ValueError as error:
        print(f"PROBLEM: {error}")
        return 1

    problems = problems_of(new)
    # A file that is fine on its own is always shown with its changes, also when it is refused for too many of them.
    readable = not problems
    lines = ["First file."]

    if not problems and len(paths) > 1:
        old = read(paths[1])
        lines = changes_between(old, new)[0]
        against = problems_against(old, new)

        if accept:
            print("Accepted by hand: " + ("; ".join(against) or "nothing"))
        else:
            problems += against

    for problem in problems:
        print(f"PROBLEM: {problem}")

    if readable:
        print(f"Holiday dates of {new['generatedOn']}, library version {new['source']['version']}")
        print()
        print("\n".join(lines[:200]) if lines else "No day changed.")

        if len(lines) > 200:
            print(f"... and {len(lines) - 200} more")

    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

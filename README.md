# Public holidays data

Public holidays of 50 countries, and of the states of 8 of them, as one JSON file. Made again every Monday.

**File:** https://raw.githubusercontent.com/PGL0815/public-holidays-data/main/holidays.json

The dates come from the open-source library [holidays](https://github.com/vacanza/holidays) (MIT, see NOTICE). They are collected with care but without any guarantee. Please check a date before you rely on it.

## What the file holds

| Field | Meaning |
|---|---|
| `format` | Number of the layout, now 1. It goes up when older readers would misunderstand the file |
| `generatedOn` | The day the file was made (UTC) |
| `source` | Library and version |
| `years` | First and last year: last year to five years ahead |
| `countries` | By three-letter code (ISO 3166-1 alpha-3, for example DEU): `name` and `days` |
| a day | `[date, name]` or `[date, name, "estimated"]` |
| `states` | Only for AUS, AUT, CAN, CHE, DEU, ESP, GBR and USA, by the code the library uses, mostly the second part of ISO 3166-2 (BY for Bavaria). `add` = holidays the state has on top, `remove` = national holidays it does not have |

**"estimated"** marks holidays that follow the moon and are not confirmed yet, for example Eid al-Fitr. They can still move by a day, rarely by more.

Good to know:

- Half days, bank holidays and school holidays are not included.
- For Hong Kong the file holds the statutory holidays, so Good Friday is missing.
- For Switzerland the country list is short, because most holidays belong to the cantons.
- A few cities with their own holidays are listed among the states, for example Augsburg.

## How it is renewed

`.github/workflows/weekly.yml` runs every Monday and can be started by hand (Actions › Weekly holiday file › Run workflow):

1. **make** gets the newest library version that is at least 7 days old and makes the file. This job cannot change the repository.
2. **publish** checks the file with Python alone and stores it. The changed days are in the commit message.
3. If anything fails, the old file stays and an issue is opened.

The check refuses a file that is damaged, loses a country or state, or changes more than 5 % of all days at once. If such a change is right, start the job by hand with "Use the new file although unusually many days changed".

## Add a country

Add its three-letter code, two-letter code and English name to `COUNTRIES` in `make_holidays.py` and start the job by hand.

## On your own computer

```
python -m pip install holidays
python make_holidays.py new.json
python check_holidays.py new.json holidays.json
python -m unittest
```

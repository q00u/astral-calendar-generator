# Astral Calendar Generator

Generates an iCalendar `.ics` file for lunar phases and seasonal events (solstice, equinox, perihelion, and aphelion).

Inspired by [https://github.com/PanderMusubi/lunar-phase-calendar](https://github.com/PanderMusubi/lunar-phase-calendar), but this script uses the Astronomical Applications API of the US Naval Observatory to get the date and time of Astronomical events, rather than calculating them using the astral Python library.

## Requirements

* Python 3.11 or later (uses the `datetime.UTC` constant)
* The icalendar package:

```sh
pip install icalendar
```

## Usage

```sh
python3 astral_calendar_gen.py
python3 astral_calendar_gen.py --start_year 2025 --end_year 2099
python3 astral_calendar_gen.py --timezone Europe/London
python3 astral_calendar_gen.py --include equinox solstice
```

| Flag | Default | Description |
| --- | --- | --- |
| `-s`, `--start_year` | current year | First year to include in the calendar |
| `-e`, `--end_year` | current year + 10 | Last year to include in the calendar |
| `-tz`, `--timezone` | `America/Los_Angeles` | Timezone used to determine the local date of each all-day event (e.g. `America/New_York`, `Europe/London`, `Australia/Sydney`) |
| `--include` | Include everything | Only include specific event types (e.g., `--include solstice equinox`) |
| `--exclude` | Exclude nothing | Exclude specific event types (e.g., `--exclude moon`) |
| `--lang`, `--language` | `en` | Language for event names and messages |

The US Naval Observatory API supports years 1700–2100; requests outside that range won't return data.

You can find a full list of valid timezone names in the IANA timezone database or by running `python3 -c "import zoneinfo; print(zoneinfo.available_timezones())"`

Event types:

* `moon`
* `season` (includes all of the below)
  * `solstice`
  * `equinox`
  * `perihelion`
  * `aphelion`

Filtering by types will also change the calendar name

Supported language codes: `de`, `en`, `es`, `fr`, `it`, `ja`, `pt`, `zh`

One semantic note: `--include solstice --exclude season` and `--include solstice` will produce identical results. The allow-list default-deny already excludes the other season types, so `--exclude season` is just redundant, not contradictory. That's intended.

## What's new

Previously, output was hand-assembled from text templates in a `templates/` directory, and the calendar was hardcoded to US Pacific Time. The generator now builds the `.ics` file directly with the `icalendar` library and accepts any IANA timezone via `--timezone`, so the `templates/` directory and its header/footer files are no longer used or needed.

Additionally, the generated UIDs for each event should be consistent. So, you can (for example) generate a new calendar with additional years, and import it into the same Google Calendar, and not end up with duplicated events.

## Wishlist

* Customize output filename
* Download API response to local file, and re-use that
* Add support for filtering by moon phase
* Add support for additional languages

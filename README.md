# Astral Calendar Generator

Generates an iCalendar `.ics` file for lunar phases and seasonal events (solstice, equinox, perihelion, and aphelion).

Inspired by [https://github.com/PanderMusubi/lunar-phase-calendar](https://github.com/PanderMusubi/lunar-phase-calendar), but this script uses the Astronomical Applications API of the US Naval Observatory to get the date and time of Astronomical events, rather than calculating them using the astral Python library.

## Requirements

* Python 3.11 or later (uses the `datetime.UTC` constant)
* Install dependencies:

```sh
pip install -r requirements.txt
```

## Usage

### Examples

```sh
# Default: current year + 10 years, local timezone and language
python3 astral_calendar_gen.py

# Custom year range
python3 astral_calendar_gen.py --start_year 2025 --end_year 2099

# Different timezone
python3 astral_calendar_gen.py --timezone Europe/London

# Only specific event types
python3 astral_calendar_gen.py --include equinox solstice

# Different language
python3 astral_calendar_gen.py --language es

# Quiet, for cron/scheduled runs
python3 astral_calendar_gen.py --quiet
```

### Primary usage flags

| Flag | Default | Description |
| --- | --- | --- |
| `-s`, `--start_year` | current year | First year to include in the calendar |
| `-e`, `--end_year` | current year + 10 | Last year to include in the calendar |
| `-tz`, `--timezone` | Local system timezone | Timezone used to determine the local date of each all-day event (e.g. `America/New_York`, `Europe/London`, `Australia/Sydney`) |
| `--include` | Include everything | Only include specific event types (e.g., `--include solstice equinox`) |
| `--exclude` | Exclude nothing | Exclude specific event types (e.g., `--exclude moon`). Exclude always wins over include for overlapping types. |
| `-lang`, `--language` | Local system language | Language for event names and messages |
| `-o`, `--output` | Derived from arguments | Output filename |
| `-q`, `--quiet` | n/a | Suppress routine progress output (warnings and errors still print). Useful for cron/scheduled runs. |

The US Naval Observatory API supports years 1700–2100. Years outside that range are skipped individually with a notice rather than failing the whole run - so a request like `--start_year 1690 --end_year 1710` still produces a calendar for 1700–1710.

### Cache flags

The script caches API responses from the US Naval Observatory to avoid unnecessary network requests. This makes subsequent runs much faster.

| Flag | Default | Description |
| --- | --- | --- |
| `--refresh-cache` | n/a | Force re-fetching from the API instead of using cached data |
| `--cache-path` | `usno_cache.json` | Path to the cache file |
| `--no-compress-cache` | n/a (cache is compressed by default) | Store the cache as plain JSON instead of gzip-compressed |
| `--cache-readonly` | n/a | Never write to the cache file (e.g. it lives on a shared or read-only location). The cache is still read normally if present. |

* The cache is automatically used if it exists
* By default it's stored gzip-compressed as `usno_cache.json.gz`; pass `--no-compress-cache` to store it as plain JSON (`usno_cache.json`) instead
* Use `--cache-path` to store the cache somewhere other than the default location
* Use `--cache-readonly` if the cache location isn't writable (e.g. a shared or read-only location) - the cache will still be read if present, just never written
* Use `--refresh-cache` to force a fresh fetch from the API for the years in this run
* The cache file is safe to delete if you want to start fresh
* If you switch between compressed and uncompressed across runs against the same `--cache-path`, both forms are read and merged automatically, and only one canonical file is kept after each save - so toggling the flag never loses previously cached years

### Discovery flags

| Flag | Description |
| --- | --- |
| `--version` | Show program version and exit |
| `--list` | List `languages` and/or `categories`, then exit (e.g. `--list languages categories`) |
| `--search-timezones` | Case-insensitive substring search of IANA timezone names, then exit (e.g. `--search-timezones america`) |
| `--detected` | Show the timezone and language that would be used by default, then exit |

Each of these prints its info and exits immediately, without generating a calendar - they take precedence over every flag above. If you combine one with calendar-building flags in the same command (e.g. `astral_calendar_gen.py --detected -tz Europe/London`), you'll see a one-line notice naming which flags were ignored, then the program exits. If more than one discovery flag is given at once, they're displayed in this order: `--search-timezones`, then `--list`, then `--detected`, then `--version`.

## Event types

| Type | Description |
| --- | --- |
| `moon` | All moon phases (New, First Quarter, Full, Last Quarter) |
| `season` | All seasonal events (includes solstice, equinox, perihelion, aphelion) |
| `solstice` | Summer and Winter Solstices |
| `equinox` | Vernal and Autumnal Equinoxes |
| `perihelion` | Perihelion (when Earth is closest to the Sun) |
| `aphelion` | Aphelion (when Earth is farthest from the Sun) |

Run `python3 astral_calendar_gen.py --list categories` to print category expansions (e.g. what `season` includes) from the script itself.

Note: Filtering by types will also change the calendar name to reflect the selection.

## Filter examples

```sh
# Only solstices and equinoxes - skip moon phases and apsides
python3 astral_calendar_gen.py --include solstice equinox

# Everything except moon phases
python3 astral_calendar_gen.py --exclude moon

# All seasonal events, but skip perihelion/aphelion
python3 astral_calendar_gen.py --include season --exclude perihelion aphelion

# Conflicting filters - exclude always wins, so this produces an EMPTY calendar
python3 astral_calendar_gen.py --include solstice --exclude season
```

### Important: Exclude Always Wins

When using conflicting `--include` and `--exclude` filters, **exclude always takes precedence**. This is intentional and ensures predictable behavior.

## Timezones

Search for a timezone by substring (case-insensitive):

```sh
python3 astral_calendar_gen.py --search-timezones america
```

Check what your system would use by default, without generating anything:

```sh
python3 astral_calendar_gen.py --detected
```

## Language Support

Supported language codes: `de`, `en`, `es`, `fr`, `it`, `ja`, `pt`, `zh`

The script automatically detects your system's language from environment variables (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`) and falls back to `locale.getdefaultlocale()`. If your system language isn't supported, it falls back to English.

Run `python3 astral_calendar_gen.py --list languages` to print the currently installed set, or `--detected` to see what your system resolves to.

### Contributing Translations

The script supports multiple languages through JSON translation files in the `translations/` directory. Any new translations added to this directory are automatically detected.

See `translations/README.md` for details translation instructions.

## Troubleshooting

### "No translation found for 'xx'; falling back to English"

The requested language code doesn't have a translation file in the `translations/` directory. The script will use English instead.

### "Failed to fetch {category} data for {year}: ..."

The US Naval Observatory API may be temporarily unavailable, or the year is outside the supported range (1700-2100). The script retries automatically with backoff before giving up; check your Internet connection and try again if it persists.

### Duplicate events in Google Calendar

UIDs are now generated consistently based on event name and date, so re-importing _should_ update existing events rather than creating duplicates. If you still see duplicates, delete the calendar and re-import.

## What's new

* **Timezones**: The generator accepts any IANA timezone via `--timezone`, instead of hardcoding everything to US Pacific Time, and defaults to your system's local timezone. Search for one with `--search-timezones`.
* **Consistent UIDs**: UIDs are based on event name and date, so subsequent runs should generate calendars compatible with any that have already been imported. No more duplicate events!
* **Caching**: API responses are cached (gzip-compressed by default) for faster subsequent runs, with automatic retry/backoff on transient API failures, and a `--cache-readonly` escape hatch for unwritable cache locations
* **Language support**: Event names and messages can now be displayed in multiple languages, auto-detected from your system locale
* **Dynamic output filenames**: Filenames now include the year range, language, timezone, and applied filters
* **Filter descriptions**: Calendar names and console output now clearly show which event types are included/excluded
* **Quiet mode**: `--quiet` suppresses routine progress output for cron/scheduled runs, while still surfacing warnings and errors
* **Discovery flags**: `--version`, `--list`, `--search-timezones`, and `--detected` let you inspect what the script supports, and what it would use by default, without leaving the command line or generating a calendar
* **No templates required**: The script now builds the `.ics` file directly with the `icalendar` library

## Development

Install test dependencies and run the test suite:

```sh
pip install -r requirements-dev.txt
pytest
```

The suite (in `tests/`) covers include/exclude filter resolution, output filename generation, translation loading, cache load/save (including the format-switching behavior described above), and end-to-end calendar generation with the network mocked out - nothing in the suite makes real API calls. It uses small, hand-crafted fixture data rather than a full year-range cache, so it stays fast and each test's expected output is easy to check by reading the test itself.

## Wishlist

* Add support for filtering by moon phase
* Add support for additional languages

## License

MIT License (see LICENSE file for details)

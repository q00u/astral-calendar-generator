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
# Default: current year + 10 years, Pacific Time
python3 astral_calendar_gen.py

# Custom year range
python3 astral_calendar_gen.py --start_year 2025 --end_year 2099

# Different timezone
python3 astral_calendar_gen.py --timezone Europe/London

# Only specific event types
python3 astral_calendar_gen.py --include equinox solstice

# Different language
python3 astral_calendar_gen.py --language es
```

| Flag | Default | Description |
| --- | --- | --- |
| `-s`, `--start_year` | current year | First year to include in the calendar |
| `-e`, `--end_year` | current year + 10 | Last year to include in the calendar |
| `-tz`, `--timezone` | Local system timezone | Timezone used to determine the local date of each all-day event (e.g. `America/New_York`, `Europe/London`, `Australia/Sydney`) |
| `--include` | Include everything | Only include specific event types (e.g., `--include solstice equinox`) |
| `--exclude` | Exclude nothing | Exclude specific event types (e.g., `--exclude moon`) |
| `-lang`, `--language` | Local system language | Language for event names and messages |
| `-o`, `--output` | Derived from arguments | Output filename |
| `--refresh-cache` | n/a | Force re-fetching from the API |

The US Naval Observatory API supports years 1700–2100; requests outside that range won't return data.

You can find a full list of valid timezone names in the IANA timezone database or by running:

```sh
python3 -c "import zoneinfo; print(zoneinfo.available_timezones())"
```

## Event types:

| Type | Description |
| --- | --- |
| `moon` | All moon phases (New, First Quarter, Full, Last Quarter) |
| `season` | All seasonal events (includes solstice, equinox, perihelion, aphelion) |
| `solstice` | Summer and Winter Solstices |
| `equinox` | Vernal and Autumnal Equinoxes |
| `perihelion` | Perihelion (when Earth is closest to the Sun) |
| `aphelion` | Aphelion (when Earth is farthest from the Sun) |

Note: Filtering by types will also change the calendar name to reflect the selection.

## Filter examples

```sh
# Only solstices and equinoxes — skip moon phases and apsides
python3 astral_calendar_gen.py --include solstice equinox

# Everything except moon phases
python3 astral_calendar_gen.py --exclude moon

# All seasonal events, but skip perihelion/aphelion
python3 astral_calendar_gen.py --include season --exclude perihelion aphelion

# Conflicting filters — exclude always wins, so this produces an EMPTY calendar
python3 astral_calendar_gen.py --include solstice --exclude season
```

### Important: Exclude Always Wins

When using conflicting `--include` and `--exclude` filters, **exclude always takes precedence**. This is intentional and ensures predictable behavior.

## Language Support

Supported language codes: `de`, `en`, `es`, `fr`, `it`, `ja`, `pt`, `zh`

The script automatically detects your system's language from environment variables (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`) and falls back to `locale.getdefaultlocale()`. If your system language isn't supported, it falls back to English.

### Contributing Translations

The script supports multiple languages through JSON translation files in the `translations/` directory. Any new translations added to this directory are automatically detected.

See `translations/README.md` for details translation instructions.

## Caching

The script caches API responses from the US Naval Observatory in `usno_cache.json` to avoid unnecessary network requests. This makes subsequent runs much faster.

* The cache is automatically used if it exists
* Use `--refresh-cache` to force a fresh fetch from the API
* The cache file is safe to delete if you want to start fresh

## Troubleshooting

### "No translation found for 'xx'; falling back to English"

The requested language code doesn't have a translation file in the `translations/` directory. The script will use English instead.

### "Failed to fetch {category} data for {year}: ..."

The US Naval Observatory API may be temporarily unavailable, or the year is outside the supported range (1700-2100). Check your Internet connection and try again.

### Duplicate events in Google Calendar

UIDs are now generated consistently based on event name and date, so re-importing _should_ update existing events rather than creating duplicates. If you still see duplicates, delete the calendar and re-import.

## What's new

* **Timezones**: The generator accepts any IANA timezone via `--timezone`, instead of hardcoding everything to US Pacific Time
* **Consistent UIDs**: UIDs are based on event name and date, so subsequent runs should generate calendars compatible with any that have already been imported. No more duplicate events!
* **Caching**: API responses are now cached in `usno_cache.json` for faster subsequent runs
* **Language support**: Event names and messages can now be displayed in multiple languages
* **Auto-detecting language**: The script automatically detects your system's language and uses it if supported
* **Dynamic output filenames**: Filenames now include the year range, language, timezone, and applied filters
* **Filter descriptions**: Calendar names and console output now clearly show which event types are included/excluded
* **No templates required**: The script now builds the `.ics` file directly with the `icalendar` library

## Wishlist

* Add support for filtering by moon phase
* Add support for additional languages

## License

MIT License (see LICENSE file for details)

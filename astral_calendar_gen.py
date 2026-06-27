#!/usr/bin/env python3

import argparse
import gzip
import hashlib
import json
import locale
import os
import socket
import sys
import time
from datetime import UTC, datetime  # Requires Python 3.11+
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from zoneinfo import ZoneInfo, available_timezones

from icalendar import Calendar, Event

VERSION = '1.3.1'

CACHE_FILENAME = 'usno_cache.json'
MIN_YEAR, MAX_YEAR = 1700, 2100  # Years supported by US Naval Observatory API
TRANSLATIONS_DIR = Path(__file__).parent / 'translations'

# Event type constants
EVENT_MOON = 'moon'
EVENT_SEASON = 'season'
EVENT_SOLSTICE = 'solstice'
EVENT_EQUINOX = 'equinox'
EVENT_PERIHELION = 'perihelion'
EVENT_APHELION = 'aphelion'
SEASON_SUBTYPES = (EVENT_SOLSTICE, EVENT_EQUINOX,
                   EVENT_PERIHELION, EVENT_APHELION)
ALL_TAGS = frozenset({EVENT_MOON, *SEASON_SUBTYPES})

# Category shorthand -> concrete tags it expands to
CATEGORY_EXPANSION = {
    EVENT_MOON: {EVENT_MOON},
    EVENT_SEASON: set(SEASON_SUBTYPES),
}

# Short, filename-safe codes for each tag
TAG_ABBREV = {
    EVENT_MOON: 'moon',
    EVENT_SOLSTICE: 'sol',
    EVENT_EQUINOX: 'equ',
    EVENT_PERIHELION: 'peri',
    EVENT_APHELION: 'aph',
}

# Human-readable labels for each tag (console + calendar name).
# NOTE: deliberately English-only for now, regardless of --lang -- these
# describe CLI filters, not calendar content.
TAG_LABEL = {
    EVENT_MOON: 'Moon',
    EVENT_SOLSTICE: 'Solstice',
    EVENT_EQUINOX: 'Equinox',
    EVENT_PERIHELION: 'Perihelion',
    EVENT_APHELION: 'Aphelion',
}


# ---------------------------------------------------------------------------
# Translations
# ---------------------------------------------------------------------------

def load_translations(lang_code='en'):
    """Load translations by layering a language file over the English base.
    Returns (translations, resolved_lang_code) -- resolved_lang_code may
    differ from lang_code if it fell back to English."""
    # Always start with English as the base
    en_file = TRANSLATIONS_DIR / 'en.json'
    if not en_file.exists():
        raise FileNotFoundError(
            f"Required translations file not found: {en_file}. "
            "Check that the translations/ directory was installed alongside the script."
        )

    with open(en_file, 'r', encoding='utf-8') as f:
        translations = json.load(f)

    # If we're not using English, overlay the language file
    if lang_code != 'en':
        lang_file = TRANSLATIONS_DIR / f'{lang_code}.json'
        if lang_file.exists():
            with open(lang_file, 'r', encoding='utf-8') as f:
                translations = deep_merge(translations, json.load(f))
        else:
            supported = get_supported_languages()
            print(f"  \u26a0\ufe0f  Warning: No translation found for '{lang_code}'.")
            print(f"  Available: {', '.join(sorted(supported))}.")
            print("Falling back to English.")
            lang_code = 'en'  # keep the resolved code in sync with what was actually loaded

    return translations, lang_code


def deep_merge(base, overlay):
    """Recursively merge overlay dict into base dict."""
    result = base.copy()
    for key, value in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def get_event_name(key, translations):
    """Get translated event name with emoji prefix."""
    # Get the translated name
    name = translations.get('event_names', {}).get(
        key, key.replace('_', ' ').title())
    # Get the emoji
    emoji = translations.get('emoji', {}).get(key, '')
    # Return formatted name with emoji prefix
    return f"{emoji} {name}".strip()


def moon_phase_name(phase_name, translations):
    """Get translated moon phase name with emoji prefix."""
    key_map = {
        'New Moon': 'new_moon',
        'First Quarter': 'first_quarter',
        'Full Moon': 'full_moon',
        'Last Quarter': 'last_quarter',
    }
    key = key_map.get(phase_name)
    return get_event_name(key, translations) if key else phase_name


def seasonal_event_name(phenom, month, translations):
    """Get translated seasonal event name with emoji prefix."""
    if phenom in ('Perihelion', 'Aphelion'):
        return get_event_name(phenom.lower(), translations)
    key_map = {
        ('Solstice', 6): 'summer_solstice',
        ('Solstice', 12): 'winter_solstice',
        ('Equinox', 3): 'vernal_equinox',
        ('Equinox', 9): 'autumnal_equinox',
    }
    key = key_map.get((phenom, month))
    return get_event_name(key, translations) if key else phenom


# ---------------------------------------------------------------------------
# Include/exclude filtering -- resolved once, up front. Exclude always wins
# over include for any tag the two have in common (see README for examples).
# ---------------------------------------------------------------------------

def _expand(types):
    """Expand category shorthands ('moon', 'season') into concrete tags."""
    if not types:
        return set()
    expanded = set()
    for t in types:
        expanded |= CATEGORY_EXPANSION.get(t, {t})
    return expanded


def resolve_included_tags(include_types, exclude_types):
    """Resolve the final set of included tags after applying include/exclude filters."""
    included = _expand(include_types) if include_types else set(ALL_TAGS)
    return included - _expand(exclude_types)


def describe_tags(tags):
    """Human-readable description of a tag set, e.g. 'Equinox, Solstice'."""
    return ', '.join(sorted(TAG_LABEL[t] for t in tags))


def describe_filters(messages, included_tags):
    """Short summary of what's included, stating whichever side (included
    vs. excluded) is more concise -- or None if nothing is filtered."""
    if included_tags == ALL_TAGS:
        return None
    missing = ALL_TAGS - included_tags
    if not included_tags:
        return 'NOTHING SELECTED'
    if len(included_tags) <= len(missing):
        return messages.get(
            'including', 'Only {tags}'
        ).format(tags=describe_tags(included_tags))
    return messages.get(
        'excluding', 'Excluding {tags}'
    ).format(tags=describe_tags(missing))


def get_supported_categories():
    """Return category shorthands ('moon', 'season') and what they expand to."""
    return CATEGORY_EXPANSION


# ---------------------------------------------------------------------------
# Output filename
# ---------------------------------------------------------------------------

def build_default_filename(start_year, end_year, timezone_str, included_tags, language='en'):
    """Build a default output filename based on years, timezone, and filters."""
    year_part = str(
        start_year) if start_year == end_year else f'{start_year}-{end_year}'
    tz_part = timezone_str.rsplit('/', 1)[-1]
    lang_part = '' if language == 'en' else f'_{language}'

    missing_tags = ALL_TAGS - included_tags
    if included_tags == ALL_TAGS:
        filter_part = ''
    elif len(included_tags) <= len(missing_tags):
        filter_part = '_only-' + \
            '-'.join(sorted(TAG_ABBREV[t] for t in included_tags))
    else:
        filter_part = '_no-' + \
            '-'.join(sorted(TAG_ABBREV[t] for t in missing_tags))

    return f'astral-calendar_{year_part}_{tz_part}{lang_part}{filter_part}.ics'


# ---------------------------------------------------------------------------
# Local cache -- load/merge/save, never wholesale-replace
# ---------------------------------------------------------------------------

def load_cache(messages, path=CACHE_FILENAME):
    """Load cached moon/season data from disk, or return empty dict if not found.
    If both a compressed and a plain cache file exist (e.g. after switching
    --no-compress-cache between runs), merge both rather than only reading
    one -- otherwise whichever file isn't read becomes stale and any years
    only present there get silently dropped on the next save."""
    cache_path = Path(path)
    compressed_path = cache_path.with_suffix('.json.gz')
    data = {'moon': {}, 'season': {}}

    # Check both possible locations and merge whatever's found, compressed first.
    # NOTE: these read failures always print, regardless of --quiet -- a
    # corrupted cache is a real problem worth knowing about even in cron mode.
    sources = [
        (compressed_path, lambda p: gzip.open(p, 'rt', encoding='utf-8')),
        (cache_path, lambda p: open(p, 'r', encoding='utf-8')),
    ]
    for candidate, opener in sources:
        if not candidate.exists():
            continue
        try:
            with opener(candidate) as f:
                loaded = json.load(f)
            data['moon'].update(loaded.get('moon', {}))
            data['season'].update(loaded.get('season', {}))
        except (json.JSONDecodeError, OSError) as e:
            print(messages.get(
                'error_cache', "  \u26a0\ufe0f  Warning: couldn't read {path} ({e}); skipping."
            ).format(path=candidate, e=e))

    return data


def save_cache(cache, path=CACHE_FILENAME, compress=True):
    """Write atomically so an interrupted run can't corrupt the cache file.
    Also removes the other format's file afterward, so there's only ever
    one cache on disk -- otherwise toggling --no-compress-cache between
    runs leaves a stale copy behind that can shadow newer data later."""
    cache_path = Path(path)
    compressed_path = cache_path.with_suffix('.json.gz')
    target = compressed_path if compress else cache_path
    other = cache_path if compress else compressed_path
    tmp_path = target.with_suffix(target.suffix + '.tmp')

    if compress:
        with gzip.open(tmp_path, 'wt', encoding='utf-8', compresslevel=9) as f:
            json.dump(cache, f)
    else:
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(cache, f)
    tmp_path.replace(target)

    if other.exists():
        other.unlink()


def fetch_with_cache(messages, category, year, url, cache, refresh_cache, max_retries=5, retry_delay=5):
    """Fetch data from the USNO API, using cache if available and not refreshing."""
    year_key = str(year)
    if not refresh_cache and year_key in cache[category]:
        return cache[category][year_key]

    for attempt in range(max_retries):
        try:
            # Include a timeout to avoid hanging indefinitely if the API is unresponsive
            response = urlopen(url, timeout=60)
            api_data = json.loads(response.read())
            cache[category][year_key] = api_data
            return api_data

        except (URLError, HTTPError, json.JSONDecodeError, socket.timeout) as e:
            if attempt < max_retries - 1:
                delay = retry_delay * (attempt + 1)  # linear backoff
                # Retry warnings always print, regardless of --quiet.
                print(messages.get(
                    'retrying', "  \u26a0\ufe0f  Attempt {attempt}/{max} failed. Retrying in {delay}s..."
                ).format(attempt=attempt + 1, max=max_retries, delay=delay))
                time.sleep(delay)
            else:
                raise RuntimeError(
                    messages.get(
                        'error_fetch', "Failed to fetch {category} data for {year}: {e}")
                    .format(category=category, year=year, e=e))


# ---------------------------------------------------------------------------
# Event fetching
# ---------------------------------------------------------------------------

def get_events_for_year(year, translations, included_tags, cache, refresh_cache, quiet=False):
    """Yield moon phases and seasonal events for a year, from cache or API."""
    messages = translations.get('messages', {})
    if not (MIN_YEAR <= year <= MAX_YEAR):
        # Routine/expected outcome (not a warning) -- suppressed under --quiet.
        if not quiet:
            print(messages.get(
                'skipping', '  Skipping {year}: Year out of USNO API range ({min}-{max})'
            ).format(year=year, min=MIN_YEAR, max=MAX_YEAR))
        return

    try:
        # Moon phases
        if included_tags & {EVENT_MOON}:
            url = f"https://aa.usno.navy.mil/api/moon/phases/year?year={year}"
            api_data = fetch_with_cache(
                messages, 'moon', year, url, cache, refresh_cache)
            for phase in api_data["phasedata"]:
                hour, minute = phase["time"].split(":")
                dt = datetime(phase["year"], phase["month"],
                              phase["day"], int(hour), int(minute), tzinfo=UTC)
                yield {"name": moon_phase_name(phase["phase"], translations), "dt": dt}

        # Seasonal events
        if included_tags & set(SEASON_SUBTYPES):
            url = f"https://aa.usno.navy.mil/api/seasons?year={year}"
            api_data = fetch_with_cache(
                messages, 'season', year, url, cache, refresh_cache)
            for event in api_data["data"]:
                if event["phenom"].lower() not in included_tags:
                    continue
                hour, minute = event["time"].split(":")
                dt = datetime(event["year"], event["month"],
                              event["day"], int(hour), int(minute), tzinfo=UTC)
                yield {"name": seasonal_event_name(event["phenom"], event["month"], translations), "dt": dt}
    except RuntimeError as e:
        # A real problem -- always printed, regardless of --quiet.
        print(messages.get("error_processing",
              "  \u26a0\ufe0f  Error processing {year}: {e}").format(year=year, e=e))
        print(messages.get("skipping_error",
              "  \u26a0\ufe0f  Skipping {year} due to error.").format(year=year))
        return


# ---------------------------------------------------------------------------
# Calendar generation
# ---------------------------------------------------------------------------

def generate(start_year, end_year, timezone_str, cache_path, translations, language='en', compress_cache=True, include_types=None, exclude_types=None,
             output_filename=None, refresh_cache=False, quiet=False, cache_readonly=False):
    """Generate an iCalendar (.ics) file for astronomical events."""
    messages = translations.get('messages', {})

    included_tags = resolve_included_tags(include_types, exclude_types)
    if not included_tags:
        raise SystemExit(
            "No event types selected -- --include/--exclude filters cancel each other out.")

    output_filename = output_filename or build_default_filename(
        start_year, end_year, timezone_str, included_tags, language)

    if not quiet:
        print(messages.get('generating', "Generating ICS for timezone: {timezone}, years: {start}-{end}").format(
            timezone=timezone_str, start=start_year, end=end_year
        ))
        filter_desc = describe_filters(messages, included_tags)
        if filter_desc:
            print(messages.get('event_types', "Event types: {filter_desc}").format(
                filter_desc=filter_desc))
        if cache_readonly:
            print(messages.get("cache_readonly",
                  "Cache is read-only; new data won't be saved."))
    else:
        filter_desc = describe_filters(messages, included_tags)

    # Create main calendar
    cal = Calendar()
    lang_code = language.upper() if language else 'EN'
    cal.add('prodid', f'-//Astral Calendar Generator//{lang_code}')
    cal.add('version', '2.0')
    cal.add('calscale', 'GREGORIAN')

    # Build calendar name based on timezone and filters
    base_name = translations.get('calendar', {}).get('name', 'Astral Calendar')
    cal_name = f"{base_name} ({timezone_str})"
    if filter_desc:
        cal_name += f" -- {filter_desc}"
    cal.add('x-wr-calname', cal_name)
    cal.add('x-wr-timezone', timezone_str)

    # Get timezone information
    tz_info = ZoneInfo(timezone_str)

    # Load cached data (moon phases and seasonal events) to avoid unnecessary API calls
    cache = load_cache(messages, cache_path)

    # Track events for UID generation
    event_count = 0
    dtstamp = datetime.now(UTC)

    # Generate events for each year
    for year in range(start_year, end_year + 1):
        if not quiet:
            print(messages.get('processing',
                  "Processing {year}...").format(year=year))

        for event in get_events_for_year(year, translations, included_tags, cache, refresh_cache, quiet):
            # Convert UTC to target timezone
            local_dt = event["dt"].astimezone(tz_info)
            event_date = local_dt.date()

            # Create event
            ical_event = Event()
            ical_event.add('dtstamp', dtstamp)
            ical_event.add('summary', event["name"])

            # Keep consistent UID generation using a hash of the event name and date
            uid_source = f'{event["name"]}-{event_date.isoformat()}'
            uid_hash = hashlib.sha1(uid_source.encode()).hexdigest()[:16]
            ical_event.add('uid', f'{uid_hash}@astral-calendar')
            ical_event.add('dtstart', event_date, parameters={'value': 'DATE'})
            ical_event.add('transp', 'TRANSPARENT')

            cal.add_component(ical_event)
            event_count += 1

        if not quiet:
            print(messages.get('progress', "  {year}: {count} events so far").format(
                year=year, count=event_count))

        # Save the updated cache to disk after each year to avoid losing data if interrupted
        # -- unless the cache is read-only, in which case we never write at all.
        if not cache_readonly:
            save_cache(cache, cache_path, compress_cache)

    # Write the calendar file
    with open(output_filename, 'wb') as ics:
        ics.write(cal.to_ical())

    if not quiet:
        print(messages.get('complete', "Calendar generated: {filename}").format(
            filename=output_filename))
        print(messages.get('total_events',
              "   Total events: {count}").format(count=event_count))
        print(messages.get('timezone', "   Timezone: {timezone}").format(
            timezone=timezone_str))

    return output_filename

# ---------------------------------------------------------------------------
# Timezones
# ---------------------------------------------------------------------------


def get_system_timezone():
    """Get the system's timezone, falling back to America/Los_Angeles."""
    # Get all available IANA timezones
    available = available_timezones()

    # Try environment variables first
    env_vars = ['TZ', 'TIMEZONE']
    for var in env_vars:
        tz = os.environ.get(var)
        if tz and tz in available:
            return tz

    # Try from datetime
    try:
        local_tz = datetime.now().astimezone().tzinfo
        if local_tz and hasattr(local_tz, 'key'):
            tz_key = local_tz.key
            if tz_key in available:
                return tz_key
    except Exception:
        pass

    # Try reading /etc/timezone (Linux/macOS)
    try:
        with open('/etc/timezone', 'r') as f:
            tz = f.read().strip()
            if tz in available:
                return tz
    except (FileNotFoundError, PermissionError, OSError):
        pass

    # Fallback to Pacific Time
    return 'America/Los_Angeles'

# ---------------------------------------------------------------------------
# Language
# ---------------------------------------------------------------------------


def get_supported_languages():
    """Return a set of supported language codes from available translation files."""
    if not TRANSLATIONS_DIR.exists():
        return {'en'}  # Fallback to English if translations directory is missing

    # Find all .json files in the translations directory
    lang_files = TRANSLATIONS_DIR.glob('*.json')
    # Extract the stem (filename without extension) for each file
    return {f.stem for f in lang_files if f.is_file()}


def get_system_language():
    """Get the system's default language code, falling back to 'en'."""
    # Check environment variables
    env_vars = ['LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG']
    for var in env_vars:
        value = os.environ.get(var)
        if value:
            # Extract language code (e.g., 'es_ES.UTF-8' -> 'es')
            parts = value.split('.')[0]  # Remove encoding
            lang_code = parts.split('_')[0]  # Get base language
            if lang_code and len(lang_code) == 2:
                return lang_code.lower()

    # Fall back to locale
    # NOTE: locale.getdefaultlocale() is deprecated and slated for removal
    # in Python 3.15. The env var checks above already cover the same
    # underlying info on POSIX systems, so this is just a last-resort net.
    try:
        lang_code, _ = locale.getdefaultlocale()
        if lang_code:
            lang_code = lang_code.split('_')[0]
            if lang_code and len(lang_code) == 2:
                return lang_code.lower()
    except Exception:
        pass

    # Default to English
    return 'en'

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main():
    """Command-line interface for generating astronomical event calendars."""
    parser = argparse.ArgumentParser(
        prog='astral_calendar_gen.py',
        description='Generate iCalendar .ics file for astronomical events'
    )
    parser.add_argument('-s', '--start_year', type=int, default=datetime.now().year,
                        help='First year to include in calendar (default: current year)')
    parser.add_argument('-e', '--end_year', type=int, default=datetime.now().year + 10,
                        help='Last year to include in calendar (default: current year + 10)')
    parser.add_argument('-tz', '--timezone', default=get_system_timezone(),
                        help='Timezone for all-day events (e.g., America/New_York, Europe/London, Australia/Sydney)')
    parser.add_argument('--include', nargs='+',
                        choices=['moon', 'season', 'solstice',
                                 'equinox', 'perihelion', 'aphelion'],
                        help='Only include specific event types (e.g., --include solstice equinox)')
    parser.add_argument('--exclude', nargs='+',
                        choices=['moon', 'season', 'solstice',
                                 'equinox', 'perihelion', 'aphelion'],
                        help='Exclude specific event types (e.g., --exclude moon). '
                        'Exclude always wins over include for overlapping types.')
    parser.add_argument('-lang', '--language', default=get_system_language(),
                        help='Language for event names and messages (e.g., en, es, fr, de, ja, zh, pt, it)')
    parser.add_argument('-o', '--output',
                        help='Output filename (default: derived from years, timezone, and filters)')
    parser.add_argument('-q', '--quiet', action='store_true',
                        help='Suppress progress output (useful for cron/scheduled runs)')
    parser.add_argument('--refresh-cache', action='store_true',
                        help='Force re-fetching from the API instead of using cached data')
    parser.add_argument('--cache-path', default=CACHE_FILENAME,
                        help='Path to the cache file (default: usno_cache.json)')
    parser.add_argument('--no-compress-cache', default=False, action='store_true',
                        help='Do not compress the cache file (default: cache is compressed)')
    parser.add_argument('--cache-readonly', action='store_true',
                        help='Never write to the cache file (e.g. it lives on a shared or read-only location)')

    # NOTE: --version is store_true here, not action='version'. argparse's
    # built-in version action prints and exits *during* parsing, before we'd
    # ever get a chance to print the "ignoring other flags" notice below --
    # handling it manually keeps that notice consistent across all four
    # discovery flags instead of --version being a silent exception.
    parser.add_argument('--version', action='store_true',
                        help='Show program version and exit')
    parser.add_argument('--list', nargs='+', choices=['languages', 'categories'],
                        help='List supported languages and/or event categories, then exit '
                        '(e.g. --list languages categories)')
    parser.add_argument('--search-timezones', metavar='SUBSTRING',
                        help='Case-insensitive substring search of IANA timezone names, then exit '
                        '(e.g. --search-timezones america)')
    parser.add_argument('--detected', action='store_true',
                        help='Show the timezone and language that would be used by default, then exit')

    args = parser.parse_args()

    # Load translations
    translations, language = load_translations(args.language)
    args.language = language  # Update args with resolved language code
    messages = translations.get('messages', {})

    # Validate year range
    if args.start_year > args.end_year:
        parser.error(messages.get("start_year_greater",
                     "Start year cannot be greater than end year"))

    # Validate timezone
    if args.timezone not in available_timezones():
        parser.error(
            messages.get("invalid_timezone", "Invalid timezone: {args_timezone}. Use --search-timezones to find one.").format(args_timezone=args.timezone))

    # Validate that we don't have conflicting include/exclude filters
    if args.include and args.exclude and set(args.include) & set(args.exclude):
        parser.error(messages.get("conflicting_filters",
                     "Cannot include and exclude the same event type"))

    # Discovery flags below all print their info and exit, taking precedence
    # over calendar generation. If a generation-related flag was also given,
    # we say so before exiting rather than silently ignoring it.
    discovery_requested = bool(
        args.search_timezones is not None or args.list or args.detected or args.version)
    if discovery_requested:
        generation_flags = [
            '-s', '--start_year', '-e', '--end_year', '-tz', '--timezone',
            '--include', '--exclude', '-lang', '--language', '-o', '--output',
            '-q', '--quiet', '--refresh-cache', '--cache-path',
            '--no-compress-cache', '--cache-readonly',
        ]

        def _flag_was_given(flag):
            # Catches both `--flag value` and `--flag=value` forms.
            return any(tok == flag or tok.startswith(flag + '=') for tok in sys.argv[1:])
        
        include_gap = False

        ignored = [flag for flag in generation_flags if _flag_was_given(flag)]
        if ignored:
            print(messages.get("ignoring_generation_flags", "Ignoring {ignored_flags} since a discovery flag was given.").format(
                ignored_flags=', '.join(ignored)))
            include_gap = True

        if args.search_timezones is not None:
            pattern = args.search_timezones.lower()
            matches = sorted(tz for tz in available_timezones()
                             if pattern in tz.lower())
            if include_gap:
                print()

            if matches:
                for tz in matches:
                    print(f"  {tz}")
            else:
                print(messages.get("no_timezones_matching", "No timezones matching '{args_search_timezones}'.").format(
                    args_search_timezones=args.search_timezones))
                
            include_gap = True

        if args.list:

            if 'languages' in args.list:
                if include_gap:
                    print()
                print(messages.get("supported_languages", "Supported languages:"))
                for lang in sorted(get_supported_languages()):
                    print(f"  {lang}")
                include_gap = True
            if 'categories' in args.list:
                if include_gap:
                    print()
                print(messages.get("available_categories",
                      "Available event categories and their expansions:"))
                for category, expansions in sorted(get_supported_categories().items()):
                    print(f"  {category}: {', '.join(sorted(expansions))}")
                include_gap = True

        if args.detected:
            if include_gap:
                print()
            print(messages.get("detected_timezone", "Detected timezone: {system_timezone}").format(
                system_timezone=get_system_timezone()))
            print(messages.get("detected_language", "Detected language: {system_language}").format(
                system_language=get_system_language()))
            include_gap = True

        if args.version:
            if include_gap:
                print()
            print(messages.get(
                "version", "Astral Calendar Generator version {VERSION}").format(VERSION=VERSION))

        return

    # Keyword arguments here on purpose -- generate() has many parameters,
    # and a positional call at that size is fragile.

    generate(
        start_year=args.start_year,
        end_year=args.end_year,
        timezone_str=args.timezone,
        cache_path=args.cache_path,
        translations=translations,
        language=args.language,
        compress_cache=not args.no_compress_cache,
        include_types=args.include,
        exclude_types=args.exclude,
        output_filename=args.output,
        refresh_cache=args.refresh_cache,
        quiet=args.quiet,
        cache_readonly=args.cache_readonly,
    )


if __name__ == '__main__':
    main()

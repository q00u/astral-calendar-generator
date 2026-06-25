#!/usr/bin/env python3

import argparse
import hashlib
import json
from datetime import UTC, datetime  # Requires Python 3.11+
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event

OUTPUT_FILENAME = 'astral-calendar.ics'
MIN_YEAR, MAX_YEAR = 1700, 2100  # Years supported by US Naval Observatory API

# Event type constants
EVENT_MOON = 'moon'
EVENT_SEASON = 'season'
EVENT_SOLSTICE = 'solstice'
EVENT_EQUINOX = 'equinox'
EVENT_PERIHELION = 'perihelion'
EVENT_APHELION = 'aphelion'
SEASON_SUBTYPES = (EVENT_SOLSTICE, EVENT_EQUINOX, EVENT_PERIHELION, EVENT_APHELION)

def load_translations(lang_code='en'):
    """Load translations by layering language file over English base."""
    translations_dir = Path(__file__).parent / 'translations'
    
    # Always start with English as the base
    en_file = translations_dir / 'en.json'
    if not en_file.exists():
        # Emergency fallback - hardcoded minimal English
        return get_english_fallback()
    
    with open(en_file, 'r', encoding='utf-8') as f:
        translations = json.load(f)
    
    # If we're not using English, overlay the language file
    if lang_code != 'en':
        lang_file = translations_dir / f'{lang_code}.json'
        if lang_file.exists():
            with open(lang_file, 'r', encoding='utf-8') as f:
                lang_translations = json.load(f)
                # Deep merge the translations
                translations = deep_merge(translations, lang_translations)
    
    return translations

def deep_merge(base, overlay):
    """Recursively merge overlay dict into base dict."""
    result = base.copy()
    for key, value in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result

def get_english_fallback():
    """Hardcoded English translations as a last resort."""
    return {
        'event_names': {
            'new_moon': 'New Moon',
            'first_quarter': 'First Quarter',
            'full_moon': 'Full Moon',
            'last_quarter': 'Last Quarter',
            'summer_solstice': 'Summer Solstice',
            'winter_solstice': 'Winter Solstice',
            'vernal_equinox': 'Vernal Equinox',
            'autumnal_equinox': 'Autumnal Equinox',
            'perihelion': 'Perihelion',
            'aphelion': 'Aphelion'
        },
        'emoji': {
            'new_moon': '🌑',
            'first_quarter': '🌓',
            'full_moon': '🌕',
            'last_quarter': '🌗',
            'summer_solstice': '☀️',
            'winter_solstice': '❄️',
            'vernal_equinox': '🌱',
            'autumnal_equinox': '🍂',
            'perihelion': '🥵',
            'aphelion': '🥶'
        },
        'calendar': {
            'name': 'Astral Calendar'
        },
        'messages': {
            'generating': 'Generating ICS for timezone: {timezone}, years: {start}-{end}',
            'processing': 'Processing {year}...',
            'skipping': '  Skipping {year}: Year out USNO API range ({min}-{max})',
            'error_moon': 'Error fetching moon phase data for {year}',
            'error_season': 'Error fetching seasonal event data for {year}',
            'complete': '✅ Calendar generated: {filename}',
            'total_events': 'Total events: {count}',
            'including': 'Including only: {types}',
            'excluding': 'Excluding: {types}',
            'progress': '  {year}: {count} events so far'
        }
    }

def get_event_name(event_type, key, translations):
    """Get translated event name with emoji prefix."""
    # Get the translated name
    name = translations.get('event_names', {}).get(key, key.replace('_', ' ').title())
    # Get the emoji
    emoji = translations.get('emoji', {}).get(key, '')
    # Return formatted name with emoji prefix
    return f"{emoji} {name}".strip()

def moon_phase_with_prefix(phase_name, translations):
    """Get translated moon phase name with emoji."""
    key_map = {
        'New Moon': 'new_moon',
        'First Quarter': 'first_quarter',
        'Full Moon': 'full_moon',
        'Last Quarter': 'last_quarter'
    }
    key = key_map.get(phase_name)
    if key:
        return get_event_name('moon', key, translations)
    return phase_name

def seasonal_event_name(phenom, month, translations):
    """Get translated seasonal event name with emoji."""
    key_map = {
        ('Solstice', 6): 'summer_solstice',
        ('Solstice', 12): 'winter_solstice',
        ('Equinox', 3): 'vernal_equinox',
        ('Equinox', 9): 'autumnal_equinox',
        ('Perihelion', None): 'perihelion',
        ('Aphelion', None): 'aphelion'
    }
    key = key_map.get((phenom, month))
    if key:
        return get_event_name('season', key, translations)
    return phenom

def should_include_event(category, subtype, include_types, exclude_types):
    """Decide whether an event should be included. The most specific
    applicable tag wins — e.g. an explicit '--include solstice' overrides
    a broader '--exclude season', and vice versa."""
    tags = [t for t in (subtype, category) if t]  # specific first, then category
    for tag in tags:
        if exclude_types and tag in exclude_types:
            return False
        if include_types and tag in include_types:
            return True
    return not include_types  # include_types is an allowlist: no match -> deny

def category_might_be_included(category, subtypes, include_types, exclude_types):
    """Cheap check used to skip the network call entirely when nothing in
    this category could possibly pass the current filters."""
    candidates = list(subtypes) + [None]
    return any(should_include_event(category, s, include_types, exclude_types) for s in candidates)

def get_events_for_year(year, translations, include_types=None, exclude_types=None):
    """Fetch moon phases and seasonal events from US Naval Observatory API."""
    messages = translations.get('messages', {})
    if not (MIN_YEAR <= year <= MAX_YEAR):
        print(messages.get('skipping', "Skipping {year}: Year out of USNO API range ({min}-{max})").format(
            year=year,
            min=MIN_YEAR,
            max=MAX_YEAR
        ))
        return

    # Moon phases
    if category_might_be_included(EVENT_MOON, (), include_types, exclude_types):
        url = f"https://aa.usno.navy.mil/api/moon/phases/year?year={year}"
        try:
            jsonstr = urlopen(url).read()
            api_data = json.loads(jsonstr)
        except (URLError, HTTPError, json.JSONDecodeError) as e:
            raise RuntimeError(messages.get('error_moon', "Failed to fetch moon phase data for {year}: {e}").format(year=year, e=e)) from e

        for phase in api_data["phasedata"]:
            hour, minute = phase["time"].split(":")
            dt = datetime(phase["year"], phase["month"], phase["day"], int(hour), int(minute), tzinfo=UTC)
            event_name = moon_phase_with_prefix(phase["phase"], translations)
            yield {"name": event_name, "dt": dt, "type": EVENT_MOON}

    # Seasonal events
    if category_might_be_included(EVENT_SEASON, SEASON_SUBTYPES, include_types, exclude_types):
        url = f"https://aa.usno.navy.mil/api/seasons?year={year}"
        try:
            jsonstr = urlopen(url).read()
            api_data = json.loads(jsonstr)
        except (URLError, HTTPError, json.JSONDecodeError) as e:
            raise RuntimeError(messages.get('error_season', "Failed to fetch seasonal event data for {year}: {e}").format(year=year, e=e)) from e

        for event in api_data["data"]:
            subtype = event["phenom"].lower()
            if not should_include_event(EVENT_SEASON, subtype, include_types, exclude_types):
                continue
            hour, minute = event["time"].split(":")
            dt = datetime(event["year"], event["month"], event["day"], int(hour), int(minute), tzinfo=UTC)
            event_name = seasonal_event_name(event["phenom"], event["month"], translations)
            yield {"name": event_name, "dt": dt, "type": EVENT_SEASON}

def generate(start_year, end_year, timezone_str, include_types=None, exclude_types=None, language='en'):
    """Generate the .ics calendar file for the specified years and timezone."""
    # Load translations
    translations = load_translations(language)
    messages = translations.get('messages', {})

    print(messages.get('generating', "Generating ICS for timezone: {timezone}, years: {start}-{end}").format(
        timezone=timezone_str,
        start=start_year,
        end=end_year
    ))
    if include_types:
        print(messages.get('including', "Including only: {types}").format(types=', '.join(include_types)))
    if exclude_types:
        print(messages.get('excluding', "Excluding: {types}").format(types=', '.join(exclude_types)))

    # Create main calendar
    cal = Calendar()
    lang_code = language.upper() if language else 'EN'
    cal.add('prodid', f'-//Astral Calendar Generator//{lang_code}')
    cal.add('version', '2.0')
    cal.add('calscale', 'GREGORIAN')
    
    # Build calendar name based on filters
    cal_name = translations.get('calendar', {}).get('name', f'Astral Calendar ({timezone_str})')
    if include_types:
        cal_name += f" — {', '.join(include_types)}"
    cal.add('x-wr-calname', cal_name)
    cal.add('x-wr-timezone', timezone_str)
    
    # Get timezone info
    tz_info = ZoneInfo(timezone_str)
    
    # Track events for UID generation
    event_count = 0
    dtstamp = datetime.now(UTC)
    
    # Generate events for each year
    for year in range(start_year, end_year + 1):
        print(messages.get('processing', "Processing {year}...").format(year=year))
        
        for event in get_events_for_year(year, translations, include_types, exclude_types):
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
        
        print(messages.get('progress', "  {year}: {count} events so far").format(year=year, count=event_count))
    
    # Write the calendar file
    with open(OUTPUT_FILENAME, 'wb') as ics:
        ics.write(cal.to_ical())
    
    print(messages.get('complete', "✅ Calendar generated: {filename}").format(filename=OUTPUT_FILENAME))
    print(messages.get('total_events', "   Total events: {count}").format(count=event_count))
    print(messages.get('excluding', "   Timezone: {timezone}").format(timezone=timezone_str))

def main():
    parser = argparse.ArgumentParser(
        prog='astral_calendar_gen.py',
        description='Generate iCalendar .ics file for astronomical events'
    )
    parser.add_argument(
        '-s', '--start_year', 
        type=int, 
        default=datetime.now().year,
        help='First year to include in calendar (default: current year)'
    )
    parser.add_argument(
        '-e', '--end_year', 
        type=int, 
        default=datetime.now().year+10,
        help='Last year to include in calendar (default: current year + 10)'
    )
    parser.add_argument(
        '-tz', '--timezone', 
        default='America/Los_Angeles',
        help='Timezone for all-day events (e.g., America/New_York, Europe/London, Australia/Sydney)'
    )
    parser.add_argument(
        '--include',
        nargs='+',
        choices=['moon', 'season', 'solstice', 'equinox', 'perihelion', 'aphelion'],
        help='Only include specific event types (e.g., --include solstice equinox)'
    )
    parser.add_argument(
        '--exclude',
        nargs='+',
        choices=['moon', 'season', 'solstice', 'equinox', 'perihelion', 'aphelion'],
        help='Exclude specific event types (e.g., --exclude moon)'
    )
    parser.add_argument(
        '--lang', '--language',
        default='en',
        help='Language for event names and messages (e.g., en, es, fr, de, ja, zh, pt, it)'
    )
    
    args = parser.parse_args()
    
    # Validate that we don't have conflicting include/exclude
    if args.include and args.exclude:
        if set(args.include) & set(args.exclude):
            parser.error("Cannot include and exclude the same event type")
    
    generate(args.start_year, args.end_year, args.timezone, args.include, args.exclude, args.language)

if __name__ == '__main__':
    main()

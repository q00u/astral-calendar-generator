#!/usr/bin/env python3

import argparse
import hashlib
import json
from datetime import UTC, datetime  # Requires Python 3.11+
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

def moon_phase_with_prefix(phase_name):
    moon_phase_symbols = {
        'New Moon': '🌑',
        'First Quarter': '🌓',
        'Full Moon': '🌕',
        'Last Quarter': '🌗'
    }
    return f"{moon_phase_symbols.get(phase_name, '')} {phase_name}".strip()

def seasonal_event_name(phenom, month):
    if phenom == "Solstice":
        if month == 6:
            return f"☀️ Summer {phenom}"
        elif month == 12:
            return f"❄️ Winter {phenom}"
    elif phenom == "Equinox":
        if month == 3:
            return f"🌱 Vernal {phenom}"
        elif month == 9:
            return f"🍂 Autumnal {phenom}"
    elif phenom == "Perihelion":
        return f"🥵 {phenom}"
    elif phenom == "Aphelion":
        return f"🥶 {phenom}"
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

def get_events_for_year(year, include_types=None, exclude_types=None):
    """Fetch moon phases and seasonal events from US Naval Observatory API."""
    if not (MIN_YEAR <= year <= MAX_YEAR):
        print(f'  Skipping {year}: Year out of USNO API range ({MIN_YEAR}-{MAX_YEAR})')
        return

    # Moon phases
    if category_might_be_included(EVENT_MOON, (), include_types, exclude_types):
        url = f"https://aa.usno.navy.mil/api/moon/phases/year?year={year}"
        try:
            jsonstr = urlopen(url).read()
            api_data = json.loads(jsonstr)
        except (URLError, HTTPError, json.JSONDecodeError) as e:
            raise RuntimeError(f"Failed to fetch moon phase data for {year}: {e}") from e

        for phase in api_data["phasedata"]:
            hour, minute = phase["time"].split(":")
            dt = datetime(phase["year"], phase["month"], phase["day"], int(hour), int(minute), tzinfo=UTC)
            event_name = moon_phase_with_prefix(phase["phase"])
            yield {"name": event_name, "dt": dt, "type": EVENT_MOON}

    # Seasonal events
    if category_might_be_included(EVENT_SEASON, SEASON_SUBTYPES, include_types, exclude_types):
        url = f"https://aa.usno.navy.mil/api/seasons?year={year}"
        try:
            jsonstr = urlopen(url).read()
            api_data = json.loads(jsonstr)
        except (URLError, HTTPError, json.JSONDecodeError) as e:
            raise RuntimeError(f"Failed to fetch seasonal event data for {year}: {e}") from e

        for event in api_data["data"]:
            subtype = event["phenom"].lower()
            if not should_include_event(EVENT_SEASON, subtype, include_types, exclude_types):
                continue
            hour, minute = event["time"].split(":")
            dt = datetime(event["year"], event["month"], event["day"], int(hour), int(minute), tzinfo=UTC)
            event_name = seasonal_event_name(event["phenom"], event["month"])
            yield {"name": event_name, "dt": dt, "type": EVENT_SEASON}

def generate(start_year, end_year, timezone_str, include_types=None, exclude_types=None):
    print(f"Generating ICS for timezone: {timezone_str}, years: {start_year}-{end_year}")
    if include_types:
        print(f"Including only: {', '.join(include_types)}")
    if exclude_types:
        print(f"Excluding: {', '.join(exclude_types)}")
    
    # Create main calendar
    cal = Calendar()
    cal.add('prodid', '-//Astral Calendar Generator//EN')
    cal.add('version', '2.0')
    cal.add('calscale', 'GREGORIAN')
    
    # Build calendar name based on filters
    cal_name = f'Astral Calendar ({timezone_str})'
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
        print(f"Processing {year}...")
        
        for event in get_events_for_year(year, include_types, exclude_types):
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
        
        print(f"  {year}: {event_count} events so far")
    
    # Write the calendar file
    with open(OUTPUT_FILENAME, 'wb') as ics:
        ics.write(cal.to_ical())
    
    print(f"\n✅ Calendar generated: {OUTPUT_FILENAME}")
    print(f"   Total events: {event_count}")
    print(f"   Timezone: {timezone_str}")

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
    
    args = parser.parse_args()
    
    # Validate that we don't have conflicting include/exclude
    if args.include and args.exclude:
        if set(args.include) & set(args.exclude):
            parser.error("Cannot include and exclude the same event type")
    
    generate(args.start_year, args.end_year, args.timezone, args.include, args.exclude)

if __name__ == '__main__':
    main()

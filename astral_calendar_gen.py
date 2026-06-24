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
MIN_YEAR, MAX_YEAR = 1700, 2100 # Years supported by US Naval Observatory API

def moon_phase_with_prefix(phase_name):
    moon_phase_symbols = {
        'New Moon': '🌑',
        'First Quarter': '🌓',
        'Full Moon': '🌕',
        'Last Quarter': '🌗'
    }
    return f"{moon_phase_symbols.get(phase_name, '')} {phase_name}".strip() # If the phase name is not in the dictionary, return it without a symbol.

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

def get_events_for_year(year):
    """Fetch moon phases and seasonal events from US Naval Observatory API."""
    if not (MIN_YEAR <= year <= MAX_YEAR):
        print(f'  Skipping {year}: Year out USNO API range ({MIN_YEAR}-{MAX_YEAR})')
        return
    # Moon phases
    url = f"https://aa.usno.navy.mil/api/moon/phases/year?year={year}"
    try:
        jsonstr = urlopen(url).read()
        api_data = json.loads(jsonstr)
    except (URLError, HTTPError, json.JSONDecodeError) as e:
        print(f"Error fetching moon phase data for {year}: {e}")
        raise RuntimeError(f"Failed to fetch moon phase data for {year}: {e}")
    phases = api_data["phasedata"]
    
    for phase in phases:
        hour, minute = phase["time"].split(":")
        dt = datetime(
            phase["year"], 
            phase["month"], 
            phase["day"], 
            int(hour), 
            int(minute), 
            tzinfo=UTC
        )
        event_name = moon_phase_with_prefix(phase["phase"])
        yield {"name": event_name, "dt": dt}
    
    # Seasonal events
    url = f"https://aa.usno.navy.mil/api/seasons?year={year}"
    try:
        jsonstr = urlopen(url).read()
        api_data = json.loads(jsonstr)
    except (URLError, HTTPError, json.JSONDecodeError) as e:
        print(f"Error fetching seasonal event data for {year}: {e}")
        raise RuntimeError(f"Failed to fetch seasonal event data for {year}: {e}")
    seasons = api_data["data"]
    
    for event in seasons:
        hour, minute = event["time"].split(":")
        dt = datetime(
            event["year"], 
            event["month"], 
            event["day"], 
            int(hour), 
            int(minute), 
            tzinfo=UTC
        )
        event_name = seasonal_event_name(event["phenom"], event["month"])
        yield {"name": event_name, "dt": dt}

def generate(start_year, end_year, timezone_str):
    print(f"Generating ICS for timezone: {timezone_str}, years: {start_year}-{end_year}")
    
    # Create main calendar
    cal = Calendar()
    cal.add('prodid', '-//Astral Calendar Generator//EN')
    cal.add('version', '2.0')
    cal.add('calscale', 'GREGORIAN')
    cal.add('x-wr-calname', f'Astral Calendar ({timezone_str})') # Include timezone in calendar name for clarity
    cal.add('x-wr-timezone', timezone_str)
    
    # Get timezone info
    tz_info = ZoneInfo(timezone_str)
    
    # Track events for UID generation
    event_count = 0
    dtstamp = datetime.now(UTC)
    
    # Generate events for each year
    for year in range(start_year, end_year + 1):
        print(f"Processing {year}...")
        
        for event in get_events_for_year(year):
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
            # No dtend for single-day events; all-day events are represented with dtstart only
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
    
    args = parser.parse_args()
    generate(args.start_year, args.end_year, args.timezone)

if __name__ == '__main__':
    main()

#!/usr/bin/env python3

import argparse
from datetime import datetime, UTC
import json
from urllib.request import urlopen
from os import getpid
from socket import getfqdn
from zoneinfo import ZoneInfo
from datetime import timedelta

OUTPUT_FILENAME = 'astral-calendar.ics'

TEMPLATE_CAL_HEADER = 'templates/calendar-header-US-PT.txt'
TEMPLATE_CAL_FOOTER = 'templates/calendar-footer.txt'
TEMPLATE_EVENT_HEADER = 'templates/event-header.txt'
TEMPLATE_EVENT_FOOTER = 'templates/event-footer.txt'

TIME_FORMAT = '%Y%m%dT%H%M%SZ'
DATE_FORMAT = '%Y%m%d'

def moon_phase_with_prefix(phase_name):
    moon_phase_symbols = {'New Moon':'🌑',
                         'First Quarter':'🌓',
                         'Full Moon': '🌕',
                         'Last Quarter': '🌗'}
    return f"{moon_phase_symbols[phase_name]} {phase_name}"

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
    url = f"https://aa.usno.navy.mil/api/moon/phases/year?year={year}"
    jsonstr = urlopen(url).read()
    api_data = json.loads(jsonstr)
    phases = api_data["phasedata"]
    for phase in phases:
        hour, minute = phase["time"].split(":")
        dt = datetime(phase["year"], phase["month"], phase["day"], int(hour), int(minute), tzinfo=UTC)
        event_name = moon_phase_with_prefix(phase["phase"])
        yield {"name": event_name, "dt": dt}
    
    url = f"https://aa.usno.navy.mil/api/seasons?year={year}"
    jsonstr = urlopen(url).read()
    api_data = json.loads(jsonstr)
    seasons = api_data["data"]
    for event in seasons:
        hour, minute = event["time"].split(":")
        dt = datetime(event["year"], event["month"], event["day"], int(hour), int(minute), tzinfo=UTC)
        event_name = seasonal_event_name(event["phenom"], event["month"])
        yield {"name": event_name, "dt": dt}

def convert_to_timezone(dt_utc, timezone_str):
    """Convert UTC datetime to target timezone and return the date."""
    target_tz = ZoneInfo(timezone_str)
    local_dt = dt_utc.astimezone(target_tz)
    return local_dt.date()

def generate(start_year, end_year, timezone_str):
    print(f"Generating ICS for timezone: {timezone_str}")
    
    # date and time
    utcnow = datetime.now(UTC)
    dtstamp = utcnow.strftime(TIME_FORMAT)

    # Create event header.
    event_header = ''
    with open(TEMPLATE_EVENT_HEADER) as header:
        for line in header:
            event_header += line.replace('DTSTAMP:', f'DTSTAMP:{dtstamp}')

    # Create event footer.
    event_footer = ''
    with open(TEMPLATE_EVENT_FOOTER) as footer:
        for line in footer:
            event_footer += line

    # event UID
    uid_format = 'UID:%(date)s-%(pid)d-%(seq)04d-%(lang)s@%(domain)s\n'
    uid_replace_values = {
        'date': dtstamp,
        'pid': getpid(),
        'domain': getfqdn()
    }
    event_seq = 1

    with open(OUTPUT_FILENAME, 'w', newline='\r\n') as ics:
        # Write iCalendar header - we need to dynamically set the timezone
        with open(TEMPLATE_CAL_HEADER) as calendar_header:
            for line in calendar_header:
                # Replace the timezone in the header
                if 'X-WR-TIMEZONE:' in line:
                    ics.write(f'X-WR-TIMEZONE:{timezone_str}\n')
                elif 'TZID:' in line and 'BEGIN:VTIMEZONE' not in line:
                    ics.write(f'TZID:{timezone_str}\n')
                elif 'X-LIC-LOCATION:' in line:
                    ics.write(f'X-LIC-LOCATION:{timezone_str}\n')
                else:
                    ics.write(line)

        # Write each iCalendar event
        for i in range(start_year, end_year + 1):
            print(f"{i}: start")
            for event in get_events_for_year(i):
                # Convert UTC datetime to target timezone and get the date
                event_date = convert_to_timezone(event["dt"], timezone_str)
                event_date_str = event_date.strftime(DATE_FORMAT)
                
                ics.write(f'{event_header.strip()}{event["name"]}\n')
                ics.write(uid_format % (dict(
                    list(uid_replace_values.items()) + list({'lang': 'en', 'seq': event_seq}.items())))
                )
                # Write as all-day event using the local date
                ics.write(f'DTSTART;VALUE=DATE:{event_date_str}\n')
                ics.write(f'DTEND;VALUE=DATE:{event_date_str}\n')
                ics.write(event_footer)
                event_seq += 1
            print(f"{i}: done")

        # Write iCalendar footer
        with open(TEMPLATE_CAL_FOOTER) as calendar_footer:
            for line in calendar_footer:
                ics.write(line)
        print(f"ICS complete: {OUTPUT_FILENAME}")

def main():
    parser = argparse.ArgumentParser(
                    prog='astral_calendar_gen.py',
                    description='Generate iCalendar .ics file for astronomical events')
    parser.add_argument('-s', '--start_year', nargs=1, default=datetime.now().year, type=int, 
                       help='First year to include in calendar')
    parser.add_argument('-e', '--end_year', nargs=1, default=2099, type=int, 
                       help='Last year to include in calendar')
    parser.add_argument('-tz', '--timezone', nargs=1, default='America/Los_Angeles', 
                       help='Timezone for all-day events (e.g., America/New_York, Europe/London)')
    args = parser.parse_args()
    
    # Handle the nargs=1 properly
    start_year = args.start_year[0] if isinstance(args.start_year, list) else args.start_year
    end_year = args.end_year[0] if isinstance(args.end_year, list) else args.end_year
    timezone = args.timezone[0] if isinstance(args.timezone, list) else args.timezone
    
    generate(start_year, end_year, timezone)

if __name__ == '__main__':
    main()

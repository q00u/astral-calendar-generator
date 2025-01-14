# Astral Calendar Generator

Generates an iCalendar .ics file for lunar phases and seasonal events (solstice, equinox, perihelion, and aphelion) for 2025-2099.

Inspired by [https://github.com/PanderMusubi/lunar-phase-calendar](https://github.com/PanderMusubi/lunar-phase-calendar), but this script uses the Astronomical Applications API of the US Naval Observatory to get the date and time of Astronomical events, rather than calculating them using the astral Python library.

## Usage
```
python3 generate.py
python3 generate.py --start_year 2025 --end_year 2099
```

## Wishlist
- Add support for other regions (time zones) and languages. Currently only English and Pacific Time are supported.

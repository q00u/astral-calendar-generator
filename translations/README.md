# Translation Guide for Astral Calendar Generator

Thank you for helping translate the Astral Calendar Generator! This guide will help you create or update translations for your language.

## How Translations Work

The script uses a **layered approach**:

1. **English (`en.json`)** is the complete base file with all translations
2. **Your language file** only needs to contain what's different from English
3. Missing translations will automatically fall back to English

This means:

- You don't need to translate everything if you don't want to
- You can focus on the most important parts first
- The program will still work even if some translations are missing

## What Needs Translation

The translation file has four main sections:

### 1. `event_names` (Required)

These are the names of astronomical events that appear in your calendar:

- `new_moon` - 🌑 New Moon
- `first_quarter` - 🌓 First Quarter
- `full_moon` - 🌕 Full Moon
- `last_quarter` - 🌗 Last Quarter
- `summer_solstice` - ☀️ Summer Solstice
- `winter_solstice` - ❄️ Winter Solstice
- `vernal_equinox` - 🌱 Vernal Equinox
- `autumnal_equinox` - 🍂 Autumnal Equinox
- `perihelion` - 🥵 Perihelion
- `aphelion` - 🥶 Aphelion

### 2. `calendar` (Recommended)

The name of the calendar that appears in your calendar application:

- `name` - "Astral Calendar"

### 3. `messages` (Optional)

Status messages shown when running the script. These are helpful for users who speak your language.

### 4. `emoji` (Optional)

The emoji prefixes for each event. These are universal, but you can customize them if you want.

## Adding a New Language

1. **Create a new file** in the `translations/` directory named with your language code (e.g., `es.json` for Spanish, `fr.json` for French)

2. **Copy only what you need** from `en.json` - you don't need to copy everything

3. **Translate the values** (the text after the colon), keeping the keys (the text before the colon) the same

## Language Codes

Use standard ISO 639-1 two-letter codes:

- `en` - English
- `es` - Spanish
- `fr` - French
- `de` - German
- `ja` - Japanese
- `zh` - Chinese (Simplified)
- `pt` - Portuguese
- `it` - Italian
- `ru` - Russian
- `ar` - Arabic
- `ko` - Korean
- `hi` - Hindi
- `nl` - Dutch

## Example: Creating a Spanish Translation

**Step 1:** Create `translations/es.json`

**Step 2:** Start with the minimal required translations:

```json
{
  "event_names": {
    "new_moon": "Luna Nueva",
    "full_moon": "Luna Llena"
  }
}

**Step 3:** Add more translations as you have time:

```json
{
  "event_names": {
    "new_moon": "Luna Nueva",
    "first_quarter": "Cuarto Creciente",
    "full_moon": "Luna Llena",
    "last_quarter": "Cuarto Menguante",
    "summer_solstice": "Solsticio de Verano",
    "winter_solstice": "Solsticio de Invierno",
    "vernal_equinox": "Equinoccio de Primavera",
    "autumnal_equinox": "Equinoccio de Otoño",
    "perihelion": "Perihelio",
    "aphelion": "Afelio"
  },
  "calendar": {
    "name": "Calendario Astral"
  }
}
```

## Testing Your Translations

Run the script with your language:

```bash
python3 astral_calendar_gen.py --lang es
```

The events in your calendar will appear in your translated language.

## Important Notes

1. Skip the emojis - They're universal and don't need translation
2. Format placeholders - In messages, keep `{timezone}`, `{year}`, `{count}`, etc. exactly as they are
3. JSON must be valid - Check for missing commas or quotes
4. Use your native alphabet - The script supports UTF-8, so you can use any writing system

## Contributing Your Translation

1. Fork the repository
2. Add your translation file
3. Submit a pull request

## Need Help?

If you have questions about a specific translation or the process, please open an issue on GitHub.

Thank you for making the Astral Calendar Generator accessible to more people!

## Summary of the Translation System

### Advantages:

1. **Minimal translation files** - Only what's different from English
2. **Universal emojis** - No need to translate symbols
3. **Graceful fallback** - Missing translations default to English
4. **Easy to add languages** - Just create a new JSON file
5. **Full UTF-8 support** - Any writing system works
6. **Self-documenting** - English file serves as complete template

### Usage Example:

```bash
# Generate calendar in Spanish
python3 astral_calendar_gen.py --lang es

# Generate in Japanese with specific events
python3 astral_calendar_gen.py --lang ja --include solstice equinox

# Generate in German with custom year range
python3 astral_calendar_gen.py --lang de -s 2025 -e 2030
```

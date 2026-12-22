import pandas as pd
import re
from fuzzywuzzy import fuzz, process
import os
from dotenv import load_dotenv

load_dotenv()

# Load the port and country lists.
ports = pd.read_csv(os.environ['PORTS_CSV'], keep_default_na=False, dtype=str)
countries = pd.read_csv(os.environ['COUNTRIES_CSV'], keep_default_na=False, dtype=str)

# Latitude and longitude are numbers; ports without coordinates become NaN
ports['latitude'] = pd.to_numeric(ports['latitude'], errors='coerce')
ports['longitude'] = pd.to_numeric(ports['longitude'], errors='coerce')


# Return the country name for a 2-letter country code (or '' if not found)
def country_name_from_code(country_code):
    result = countries.loc[countries['country_code'] == country_code, 'name']
    return result.iloc[0] if not result.empty else ''


# Return the 2-letter country code for a country name (or None if not found)
def country_code_from_name(country_name):
    result = countries.loc[countries['name'] == country_name, 'country_code']
    return result.iloc[0] if not result.empty else None


# Remove common suffixes (e.g. OFF, ANCH, ANCHORAGE, HARBOUR, etc.) only if they appear at the END of the port name.
def clean_port_name(name):
    suffixes = {
        "OFF", "ANCH", "ANCHORAGE", "HARBOUR", "HBR",
        "PORT", "OPL", "ROADS", "ROADSTEAD", "PWBGA",
        "BAY", "PEBGA", "SEA", "TRIAL"
    }

    words = name.upper().split()

    # Keep removing suffixes from the end until no more matches
    while words and words[-1] in suffixes:
        words.pop()

    return " ".join(words)


# Convert 'St.' or 'St' (when used as a standalone prefix) into 'Saint' in port names.
def expand_st_to_saint(name):
    # Use regex with word boundaries to avoid changing substrings in other words
    return re.sub(r'\bST[.]?\b', 'Saint', name, flags=re.IGNORECASE)


# Split a raw port name into the main name and an optional country code.
def split_name_and_subdivision(raw_destination):
    if ',' in raw_destination:
        parts = [p.strip() for p in raw_destination.split(',', 1)]
        return parts[0], parts[1]  # (name, country code)

    if '-' in raw_destination:
        parts = [p.strip() for p in raw_destination.split('-', 1)]
        return parts[0], parts[1]
    return raw_destination.strip(), None


def lookup_locode(locode):
    # Look up a UN LOCODE and return its name and country.
    locode = locode.replace(' ', '').upper()
    result = ports.loc[ports['locode'] == locode]
    if not result.empty:
        port = result.iloc[0]
        return locode, port['port_name'], country_name_from_code(port['country_code'])
    return '', '', ''


def lookup_plain_name(name, country_of_origin=None, subdivision_code=None):
    # Expand "St" to "Saint"
    name = expand_st_to_saint(name.strip().title())

    # First try exact match
    result = ports.loc[ports['port_name'] == name]

    # If a country code was given after the name (e.g. "ROTTERDAM, NL"), filter by it
    if subdivision_code and not result.empty:
        filtered = result.loc[result['country_code'] == subdivision_code.upper()]
        if not filtered.empty:
            result = filtered

    # If country_of_origin provided, use as secondary filter
    if country_of_origin and not result.empty:
        country_code = country_code_from_name(country_of_origin)
        if country_code:
            filtered = result.loc[result['country_code'] == country_code]
            if not filtered.empty:
                result = filtered

    # Return if match found
    if not result.empty:
        port = result.iloc[0]
        return port['locode'], name, country_name_from_code(port['country_code'])

    # Fuzzy fallback
    best_match = process.extractOne(name, ports['port_name'], scorer=fuzz.partial_ratio, processor=None)
    if best_match and best_match[1] >= 70:
        match_name = best_match[0]
        result = ports.loc[ports['port_name'] == match_name]
        if not result.empty:
            port = result.iloc[0]
            return port['locode'], match_name, country_name_from_code(port['country_code'])

    return '', '', ''


def parse_with_separator(raw_destination, country_of_origin=None):
    # Handle destinations with separators (e.g. 'OMSUH>>NLVLI').
    for sep in ['>>', '->', '=>', '<->', '<>', '-', '>']:
        if sep in raw_destination:
            destination = raw_destination.split(sep, 1)[1].strip()
            if len(destination.replace(' ', '')) == 5:
                return lookup_locode(destination)
            elif not any(char.isdigit() for char in destination):
                return lookup_plain_name(destination, country_of_origin)
    return '', '', ''


# Main entry function for resolving raw destinations into structured info.
def get_destination(raw_destination, country_of_origin=None):
    if raw_destination.lower() == "coastguard" or "fishing" in raw_destination.lower():
        return None, None, None
    raw_destination = raw_destination.strip()
    raw_destination = clean_port_name(raw_destination)
    # If nothing is left after removing suffixes (e.g. "ANCH"), there is no destination to match
    if not raw_destination:
        return None, None, None
    # CASE 1: Direct LOCODE
    if len(raw_destination.replace(' ', '')) == 5:
        code, name, country = lookup_locode(raw_destination)
        if code:
            return code, name, country
    # CASE 2: With separator
    code, name, country = parse_with_separator(raw_destination, country_of_origin)
    if code:
        return code, name, country
    # CASE 3: Plain name (possibly followed by a country code)
    if not any(char.isdigit() for char in raw_destination):
        main_name, subdivision_code = split_name_and_subdivision(raw_destination)
        code, name, country = lookup_plain_name(main_name, country_of_origin, subdivision_code)
        if code:
            return code, name, country

    # Fallback fuzzy match if everything else fails
    best_match = process.extractOne(raw_destination.title(), ports['port_name'], scorer=fuzz.token_sort_ratio, processor=None)
    if best_match and best_match[1] >= 70:
        match_name = best_match[0]
        port = ports.loc[ports['port_name'] == match_name].iloc[0]
        return port['locode'], match_name, country_name_from_code(port['country_code'])

    return None, None, None


# Returns the port's coordinates as decimal (latitude, longitude), or None if unknown.
def destination_to_coordinates(destination_locode):
    result = ports.loc[ports['locode'] == destination_locode]
    if result.empty:
        return None
    port = result.iloc[0]
    if pd.isna(port['latitude']) or pd.isna(port['longitude']):
        return None
    return float(port['latitude']), float(port['longitude'])
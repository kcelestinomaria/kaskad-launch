"""Finding countries and sectors named in text.

A country being named is not proof that the country was attacked. Everything built from these matches is
stored as `inferred` with the matched words in the rationale.
"""

import json
import re
from functools import lru_cache

from app.core.config import settings

from .base import Ent

# English demonyms and common short forms, then Swedish names and adjectives (CERT-SE publishes in Swedish).
WORDS = {
    "US": "American|United States|U.S.|USA|US|amerikansk|amerikanska|amerikanskt",
    "GB": "British|Britain|UK|U.K.|England|Scottish|Scotland|Welsh|brittisk|brittiska|Storbritannien|London",
    "SE": "Swedish|Swede|Sverige|Sveriges|svensk|svenska|svenskt|Stockholm", "NO": "Norwegian|Norge|norsk|norska",
    "DK": "Danish|Danmark|dansk|danska", "FI": "Finnish|finsk|finska|finländsk|finländska", "IS": "Icelandic|Island",
    "DE": "German|Tyskland|tysk|tyska|tyskt|Berlin", "FR": "French|Frankrike|fransk|franska|franskt|Paris",
    "ES": "Spanish|Spanien|spansk|spanska|spanskt", "PT": "Portuguese|portugisisk|portugisiska",
    "IT": "Italian|Italien|italiensk|italienska", "NL": "Dutch|Nederländerna|nederländsk|nederländska|Holland",
    "BE": "Belgian|Belgien|belgisk|belgiska", "LU": "Luxemburg", "IE": "Irish|Irland|irländsk|irländska",
    "CH": "Swiss|Schweiz|schweizisk|schweiziska", "AT": "Austrian|Österrike|österrikisk|österrikiska",
    "PL": "Polish|Polen|polsk|polska", "CZ": "Czech|Czech Republic|Tjeckien|tjeckisk|tjeckiska",
    "SK": "Slovak|Slovakien", "HU": "Hungarian|Ungern|ungersk|ungerska", "RO": "Romanian|Rumänien|rumänsk|rumänska",
    "BG": "Bulgarian|Bulgarien", "GR": "Greek|Grekland|grekisk|grekiska", "HR": "Croatian|Kroatien",
    "SI": "Slovenian|Slovenien", "RS": "Serbian|Serbien", "AL": "Albanian|Albanien", "MD": "Moldovan|Moldavien",
    "EE": "Estonian|Estland|estnisk|estniska", "LV": "Latvian|Lettland|lettisk|lettiska",
    "LT": "Lithuanian|Litauen|litauisk|litauiska", "UA": "Ukrainian|Ukraina|ukrainsk|ukrainska|Kyiv",
    "RU": "Russian|Ryssland|rysk|ryska|ryskt|Kremlin|Moscow", "BY": "Belarusian", "GE": "Georgian government",
    "TR": "Turkish|Türkiye|Turkiet|turkisk|turkiska", "IL": "Israeli|israelisk|israeliska",
    "IR": "Iranian|iransk|iranska|Tehran", "IQ": "Iraqi|Irak", "SA": "Saudi", "AE": "UAE|Emirati|Emirates",
    "LY": "Libyan|Libyen|libysk|libyska", "EG": "Egyptian|Egypten", "MA": "Moroccan|Marocko", "NG": "Nigerian",
    "KE": "Kenyan", "ZA": "South African|Sydafrika", "GH": "Ghanaian", "ET": "Ethiopian",
    "IN": "Indian|Indien|indisk|indiska", "PK": "Pakistani", "BD": "Bangladeshi", "LK": "Sri Lankan",
    "CN": "Chinese|Kina|kinesisk|kinesiska|Beijing", "TW": "Taiwanese", "HK": "Hong Kong",
    "JP": "Japanese|japansk|japanska|Tokyo", "KR": "South Korean|South Korea|Sydkorea|sydkoreansk|sydkoreanska",
    "KP": "North Korean|North Korea|DPRK|Nordkorea|nordkoreansk|nordkoreanska", "VN": "Vietnamese",
    "TH": "Thai", "ID": "Indonesian|Indonesien", "MY": "Malaysian", "SG": "Singaporean", "PH": "Philippine|Filipino",
    "AU": "Australian|Australien|australisk|australiska", "NZ": "New Zealander|Nya Zeeland",
    "CA": "Canadian|Kanada|kanadensisk|kanadensiska", "MX": "Mexican", "BR": "Brazilian|Brasilien|brasiliansk",
    "AR": "Argentine|Argentinian", "CL": "Chilean", "CO": "Colombian", "PE": "Peruvian", "VE": "Venezuelan",
    "CR": "Costa Rican", "CU": "Cuban",
}
# Countries whose English name is also something else in these feeds.
AMBIGUOUS = {"GE", "JO", "TD", "GS"}

SECTORS = {
    "Health": r"hospital|health|medical|clinic|patient|pharma|diagnostic|sjukhus|vård|sjukvård",
    "Finance": r"bank|payment|financ|credit card|insur|crypto(?!graph)|exchange|betalkort|betaltjänst|försäkring",
    "Energy": r"energy|electric|power grid|oil|gas company|utility|utilities|energi|elnät",
    "Transport": r"rail|airline|airport|shipping|port authority|logistics|transit|järnväg|flygplats|tåg",
    "Telecoms": r"telecom|mobile operator|internet provider|telekom|teleoperatör",
    "Education": r"universit|school|college|student|skola|skolor",
    "Government": r"government|ministry|municipal|federal agenc|city council|county|parliament|myndighet|kommun|regering",
    "Water": r"water (?:system|utility|sector|plant)|wastewater|vattenverk",
    "Retail and food": r"retail|supermarket|grocer|food|nestl|butik|livsmedel",
    "Technology": r"software|cloud|saas|tech(?:nology)? (?:firm|giant|company)|\bapp\b|chipmaker|molntjänst",
    "Media": r"broadcaster|newspaper|\bmedia\b(?! gateway)|tidning",
    "Defence": r"defen[cs]e|military|army|navy|försvar",
}


@lru_cache
def countries() -> dict[str, dict]:
    rows = json.loads((settings().data_dir / "geo" / "countries.json").read_text("utf-8"))
    return {r["iso"]: r for r in rows}


@lru_cache
def _country_patterns() -> list[tuple[str, re.Pattern]]:
    out = []
    for iso, row in countries().items():
        words = [] if iso in AMBIGUOUS else [re.escape(row["name"])]
        words += [re.escape(w) for w in WORDS.get(iso, "").split("|") if w]
        if words:
            out.append((iso, re.compile(rf"(?<![\w-])(?:{'|'.join(sorted(words, key=len, reverse=True))})(?!\w)")))
    return out


# "Russian hackers", "China-linked", "US indicts": the country is named as origin or authority, not as affected.
NOT_AFFECTED = re.compile(
    r"(?:-(?:linked|backed|nexus|aligned|sponsored|based|speaking|affiliated|stödda|kopplade)"
    r"|(?:\s+[\w-]+){0,2}\s+(?:hackers?|cyberspies|spies|threat actors?|attackers?|gang|APT|espionage|intelligence|"
    r"hotaktör\w*|hackare|charges?|charged|indict\w*|unseals?|sanctions?|sanctioned|prosecutors?|court|extradit\w*|"
    r"arrests?|police|authorities|warns?|Justice|polis\w*))\b", re.I)


def find_countries(text: str) -> list[tuple[str, str]]:
    """[(iso, matched words)] for places named as affected, in order of appearance."""
    found = []
    for iso, pattern in _country_patterns():
        for m in pattern.finditer(text):
            if not NOT_AFFECTED.match(text, m.end()):
                found.append((m.start(), iso, m.group(0)))
                break
    return [(iso, word) for _, iso, word in sorted(found)]


def find_sectors(text: str) -> list[tuple[str, str]]:
    out = []
    for name, pattern in SECTORS.items():
        if m := re.search(rf"(?<!\w)(?:{pattern})", text, re.I):
            out.append((name, m.group(0)))
    return out


def country(iso: str) -> Ent:
    row = countries()[iso]
    return Ent("country", iso, row["name"], verification="verified",
               meta={"iso": iso, "continent": row["continent"], "lat": row["lat"], "lon": row["lon"]})


def sector(name: str) -> Ent:
    return Ent("sector", name, name, verification="verified")


@lru_cache
def by_name() -> dict[str, str]:
    extra = {
        "Korea, Republic of": "KR", "Korea, Democratic People's Republic of": "KP", "Iran, Islamic Republic of": "IR",
        "Turkey": "TR", "Russia": "RU", "Czech Republic": "CZ", "Macedonia": "MK", "Moldova, Republic of": "MD",
        "United States": "US", "Syrian Arab Republic": "SY", "Syria": "SY", "Viet Nam": "VN", "Hong Kong": "HK",
        "Palestine": "PS", "Bosnia and Herzegovina": "BA", "Serbia": "RS", "Tanzania": "TZ", "Holy See (Vatican City State)": "VA",
        "Venezuela, Bolivarian Republic of": "VE", "Bolivia, Plurinational State of": "BO", "Myanmar": "MM",
        "Lao People's Democratic Republic": "LA", "Brunei": "BN", "Dominican Republic": "DO", "Kosovo": "XK",
        "Congo, the Democratic Republic of the": "CD", "Cote d'Ivoire": "CI", "South Sudan": "SS", "Libya": "LY",
        "North Macedonia": "MK", "Czechia": "CZ", "United Kingdom": "GB", "China": "CN", "Micronesia": "FM",
    }
    names = {r["name"]: iso for iso, r in countries().items()} | {r["long"]: iso for iso, r in countries().items()}
    return names | {k: v for k, v in extra.items() if v in countries()}

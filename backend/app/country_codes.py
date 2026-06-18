"""Map dataset team names to ISO 3166-1 alpha-2 codes for flag rendering
(frontend uses https://flagcdn.com/{code}.svg)."""

TEAM_TO_ISO2 = {
    "France": "fr", "Senegal": "sn", "Iraq": "iq", "Norway": "no",
    "Argentina": "ar", "Algeria": "dz", "Austria": "at", "Jordan": "jo",
    "Portugal": "pt", "DR Congo": "cd", "Brazil": "br", "Germany": "de",
    "Spain": "es", "England": "gb-eng", "Italy": "it", "Netherlands": "nl",
    "Belgium": "be", "Croatia": "hr", "Uruguay": "uy", "Colombia": "co",
    "Mexico": "mx", "United States": "us", "USA": "us", "Canada": "ca",
    "Japan": "jp", "South Korea": "kr", "Korea Republic": "kr",
    "Australia": "au", "Morocco": "ma", "Switzerland": "ch", "Denmark": "dk",
    "Poland": "pl", "Serbia": "rs", "Ghana": "gh", "Cameroon": "cm",
    "Tunisia": "tn", "Egypt": "eg", "Nigeria": "ng", "Ivory Coast": "ci",
    "Saudi Arabia": "sa", "Qatar": "qa", "Iran": "ir", "China PR": "cn",
    "Ecuador": "ec", "Chile": "cl", "Peru": "pe", "Paraguay": "py",
    "Sweden": "se", "Ukraine": "ua", "Wales": "gb-wls", "Scotland": "gb-sct",
    "Republic of Ireland": "ie", "Turkey": "tr", "Greece": "gr",
    "Czech Republic": "cz", "Slovakia": "sk", "Hungary": "hu",
    "Romania": "ro", "Russia": "ru", "Finland": "fi", "Iceland": "is",
    "New Zealand": "nz", "Panama": "pa", "Costa Rica": "cr", "Jamaica": "jm",
    "Honduras": "hn", "South Africa": "za", "DR Congo ": "cd",
    "Zambia": "zm", "Mali": "ml", "Burkina Faso": "bf", "Gabon": "ga",
    "Cape Verde": "cv", "Curacao": "cw", "Haiti": "ht", "Uzbekistan": "uz",
    "Czechia": "cz",
    "Jordan ": "jo", "India": "in", "Indonesia": "id", "Vietnam": "vn",
    "Bolivia": "bo", "Venezuela": "ve", "Israel": "il", "Kosovo": "xk",
    "Bosnia and Herzegovina": "ba", "Slovenia": "si", "Albania": "al",
    "North Macedonia": "mk", "Montenegro": "me", "Northern Ireland": "gb-nir",
    "Luxembourg": "lu", "Georgia": "ge", "Armenia": "am", "Azerbaijan": "az",
}


def iso2_for(team: str) -> str | None:
    return TEAM_TO_ISO2.get(team)

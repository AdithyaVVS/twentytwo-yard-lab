"""Canonical franchise and ground names.

Unknown names raise on purpose: a new team or venue spelling must be mapped by a person,
not silently counted as a new one.
"""

_RENAMED = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}

# Deccan Chargers is not Sunrisers Hyderabad; Pune Warriors is not Rising Pune Supergiant.
_CURRENT = {
    "Chennai Super Kings", "Deccan Chargers", "Delhi Capitals", "Gujarat Lions",
    "Gujarat Titans", "Kochi Tuskers Kerala", "Kolkata Knight Riders", "Lucknow Super Giants",
    "Mumbai Indians", "Pune Warriors", "Punjab Kings", "Rajasthan Royals",
    "Rising Pune Supergiant", "Royal Challengers Bengaluru", "Sunrisers Hyderabad",
}

# (canonical name, city, country, every spelling seen in the data)
_GROUNDS = [
    ("ACA-VDCA Stadium", "Visakhapatnam", "India",
     ["Andhra Cricket Association-Visakhapatnam District Cricket Association Stadium, Visakhapatnam"]),
    ("Arun Jaitley Stadium", "Delhi", "India", ["Arun Jaitley Stadium", "Feroz Shah Kotla, Delhi"]),
    ("Barabati Stadium", "Cuttack", "India", ["Barabati Stadium, Cuttack"]),
    ("Barsapara Cricket Stadium", "Guwahati", "India", ["Barsapara Cricket Stadium, Guwahati"]),
    ("Ekana Cricket Stadium", "Lucknow", "India",
     ["Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow"]),
    ("Brabourne Stadium", "Mumbai", "India", ["Brabourne Stadium, Mumbai"]),
    ("Buffalo Park", "East London", "South Africa", ["Buffalo Park, East London"]),
    ("Diamond Oval", "Kimberley", "South Africa", ["Diamond Oval, Kimberley"]),
    ("DY Patil Stadium", "Navi Mumbai", "India", ["Dr DY Patil Sports Academy, Navi Mumbai"]),
    ("Dubai International Cricket Stadium", "Dubai", "United Arab Emirates",
     ["Dubai International Cricket Stadium"]),
    ("Eden Gardens", "Kolkata", "India", ["Eden Gardens, Kolkata"]),
    ("Green Park", "Kanpur", "India", ["Green Park, Kanpur"]),
    ("HPCA Stadium", "Dharamsala", "India",
     ["Himachal Pradesh Cricket Association Stadium, Dharamsala"]),
    ("Holkar Cricket Stadium", "Indore", "India", ["Holkar Cricket Stadium, Indore"]),
    ("JSCA Stadium", "Ranchi", "India", ["JSCA International Stadium Complex, Ranchi"]),
    ("Kingsmead", "Durban", "South Africa", ["Kingsmead, Durban"]),
    ("M Chinnaswamy Stadium", "Bengaluru", "India",
     ["M Chinnaswamy Stadium, Bangalore", "M Chinnaswamy Stadium, Bengaluru"]),
    ("MA Chidambaram Stadium", "Chennai", "India", ["MA Chidambaram Stadium"]),
    ("Maharaja Yadavindra Singh Stadium", "New Chandigarh", "India",
     ["Maharaja Yadavindra Singh International Cricket Stadium, New Chandigarh"]),
    ("MCA Stadium", "Pune", "India",
     ["Maharashtra Cricket Association Stadium, Pune", "Subrata Roy Sahara Stadium, Pune"]),
    ("Mangaung Oval", "Bloemfontein", "South Africa", ["Mangaung Oval, Bloemfontein"]),
    ("Narendra Modi Stadium", "Ahmedabad", "India",
     ["Narendra Modi Stadium, Ahmedabad", "Sardar Patel Stadium, Motera, Ahmedabad"]),
    ("Nehru Stadium", "Kochi", "India", ["Nehru Stadium, Kochi"]),
    ("Newlands", "Cape Town", "South Africa", ["Newlands, Cape Town"]),
    ("PCA IS Bindra Stadium", "Mohali", "India",
     ["Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh",
      "Punjab Cricket Association Stadium, Mohali, Chandigarh"]),
    ("Rajiv Gandhi Stadium", "Hyderabad", "India", ["Rajiv Gandhi International Stadium, Uppal"]),
    ("Saurashtra CA Stadium", "Rajkot", "India",
     ["Saurashtra Cricket Association Stadium, Rajkot"]),
    ("Sawai Mansingh Stadium", "Jaipur", "India", ["Sawai Mansingh Stadium, Jaipur"]),
    ("Shaheed Veer Narayan Singh Stadium", "Raipur", "India",
     ["Shaheed Veer Narayan Singh International Stadium, Raipur"]),
    ("Sharjah Cricket Stadium", "Sharjah", "United Arab Emirates", ["Sharjah Cricket Stadium"]),
    ("Sheikh Zayed Stadium", "Abu Dhabi", "United Arab Emirates",
     ["Sheikh Zayed Stadium, Abu Dhabi"]),
    ("St George's Park", "Port Elizabeth", "South Africa", ["St George's Park, Port Elizabeth"]),
    ("SuperSport Park", "Centurion", "South Africa", ["SuperSport Park, Centurion"]),
    ("VCA Stadium, Jamtha", "Nagpur", "India",
     ["Vidarbha Cricket Association Stadium, Jamtha, Nagpur"]),
    ("Wanderers Stadium", "Johannesburg", "South Africa", ["Wanderers Stadium, Johannesburg"]),
    ("Wankhede Stadium", "Mumbai", "India", ["Wankhede Stadium, Mumbai"]),
]

GROUNDS_BY_ALIAS = {
    alias: (name, city, country)
    for name, city, country, aliases in _GROUNDS
    for alias in aliases
}


def franchise(team: str) -> str:
    name = _RENAMED.get(team, team)
    if name not in _CURRENT:
        raise ValueError(f"Unmapped team name: {team!r}. Add it to pipeline/normalize.py")
    return name


def ground(venue: str) -> tuple[str, str, str]:
    try:
        return GROUNDS_BY_ALIAS[venue]
    except KeyError:
        raise ValueError(f"Unmapped venue: {venue!r}. Add it to pipeline/normalize.py") from None

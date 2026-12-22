ship_types = {20: ("Wing In Ground", "olivedrab"), 21: ("Wing in Ground", "olivedrab"),
              22: ("Wing in Ground", "olivedrab"), 23: ("Wing in Ground", "olivedrab"),
              24: ("Wing in Ground", "olivedrab"), 25: ("Wing in Ground", "olivedrab"),
              26: ("Wing in Ground", "olivedrab"), 27: ("Wing in Ground", "olivedrab"),
              28: ("Wing in Ground", "olivedrab"), 29: ("Wing in Ground", "olivedrab"), 30: ("Fishing", "gold"),
              31: ("Towing", "darkgreen"), 32: ("Towing", "darkgreen"),
              33: ("Dredging or Underwater Operations", "black"), 34: ("Diving Operations", "magenta"),
              35: ("Military Operations", "indigo"),
              36: ("Sailing Boat", "darkslateblue"), 37: ("Pleasure Craft", "peachpuff"),
              40: ("High Speed Craft", "darkorange"), 41: ("High Speed Craft", "darkorange"),
              42: ("High Speed Craft", "darkorange"), 43: ("High Speed Craft", "darkorange"),
              44: ("High Speed Craft", "darkorange"), 45: ("High Speed Craft", "darkorange"),
              46: ("High Speed Craft", "darkorange"), 47: ("High Speed Craft", "darkorange"),
              48: ("High Speed Craft", "darkorange"), 49: ("High Speed Craft", "darkorange"),
              50: ("Pilot Vessel", "lightgreen"), 51: ("Search and Rescue vessel", "whitesmoke"),
              52: ("Tug Boat", "silver"), 53: ("Port Tender", "limegreen"),
              54: ("Anti-pollution Vessels", "sienna"), 55: ("Law Enforcement", "saddlebrown"),
              56: ("Spare - Local Vessel", "darkgoldenrod"),
              57: ("Spare - Local Vessel", "darkgoldenrod"), 58: ("Medical Transport", "tomato"),
              59: ("Noncombatant ship", "lightcoral"), 60: ("Passenger Ship", "crimson"),
              61: ("Passenger Ship", "crimson"), 62: ("Passenger Ship", "crimson"), 63: ("Passenger Ship", "crimson"),
              64: ("Passenger Ship", "crimson"),
              65: ("Passenger Ship", "crimson"), 66: ("Passenger Ship", "crimson"), 67: ("Passenger Ship", "crimson"),
              68: ("Passenger Ship", "crimson"),
              69: ("Passenger Ship", "crimson"), 70: ("Cargo", "forestgreen"), 71: ("Cargo", "forestgreen"),
              72: ("Cargo", "forestgreen"), 73: ("Cargo", "forestgreen"),
              74: ("Cargo", "forestgreen"), 75: ("Cargo", "forestgreen"), 76: ("Cargo", "forestgreen"),
              77: ("Cargo", "forestgreen"), 78: ("Cargo", "forestgreen"),
              79: ("Cargo", "forestgreen"), 80: ("Tanker", "navy"), 81: ("Tanker", "navy"), 82: ("Tanker", "navy"),
              83: ("Tanker", "navy"), 84: ("Tanker", "navy"),
              85: ("Tanker", "navy"), 86: ("Tanker", "navy"), 87: ("Tanker", "navy"), 88: ("Tanker", "navy"),
              89: ("Tanker", "navy"), 90: ("Other Type", "royalblue"),
              91: ("Other Type", "royalblue"), 92: ("Other Type", "royalblue"), 93: ("Other Type", "royalblue"),
              94: ("Other Type", "royalblue"), 95: ("Other Type", "royalblue"),
              96: ("Other Type", "royalblue"), 97: ("Other Type", "royalblue"), 98: ("Other Type", "royalblue"),
              99: ("Other Type", "royalblue")}


# Get the ship type string
def get_ship_type(ship_type):
    try:
        ship_tuple = ship_types[ship_type]
    except:
        return "Unknown"
    return ship_tuple[0]


# Get the colour of the ship that will be used in the map
def get_ship_colour(ship_type):
    try:
        ship_tuple = ship_types[ship_type]
    except:
        return "gray"
    return ship_tuple[1]

# Map each ship type name to its map colour, e.g. "Fishing" -> "Gold"
ship_colours_by_name = {name: colour for name, colour in ship_types.values()}

# Get the map colour from a ship type name (used when the type comes from the database)
def get_ship_colour_from_name(ship_type_name):
    try:
        colour = ship_colours_by_name[ship_type_name]
    except:
        return "gray"
    return colour
# NaviCargo

Live ship tracking, sea-route planning and shipping-emissions estimates, built in Python.

NaviCargo streams real-time AIS data from ships across Europe, shows them on an interactive map, and stores ship and voyage data in PostgreSQL.

![NaviCargo live map](assets/screenshot_live_map.png)

## Features

- **Live map:** thousands of ships in the North Sea, Baltic and Mediterranean, colour-coded by type, filterable by type and country
- **Ship pages:** position, speed, course, size and destination for any ship
- **Route and emissions calculator:** shortest sea route between two ports, with distance, journey time and CO₂ per container shipment (login required)
- **Accounts:** sign-up and login with scrypt-hashed passwords

## How it works

- Two WebSocket streams from [Open Waters AIS](https://openwaters.io/ais/) run in background threads
- Messages update an in-memory pandas DataFrame (for the live map) and are written to PostgreSQL in batched upserts
- Locks keep the shared DataFrame, buffers and database connection safe across threads
- Routes use a k-nearest-neighbour graph of sea waypoints and a shortest-path search (networkx)
- Free-text ship destinations are matched to UN/LOCODE ports with exact and fuzzy matching

**Tech:** Python · Dash · Plotly · pandas · PostgreSQL (psycopg 3) · networkx · scikit-learn

## Getting started

Requires Python 3.10+, PostgreSQL, and a free [Open Waters token](https://openwaters.io/ais/token/).

```bash
git clone https://github.com/PaegannSridar/NaviCargo.git
cd NaviCargo
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
createdb navicargo
```

Create a `.env` file:

```
OPENWATERS_API_KEY=your_token
DATABASE_URL=postgresql://localhost:5432/navicargo
PORTS_CSV=UN_LOCODE.csv
COUNTRIES_CSV=UN_COUNTRY_CODE.csv
```

Run `python main.py` and open http://127.0.0.1:8050. Tables are created and port data is loaded on first run.

## Data sources

- Live AIS data: [Open Waters AIS](https://openwaters.io/ais/) and its data sources
- Ports: [UN/LOCODE](https://unece.org/trade/cefact/unlocode-code-list-country-and-territory)
- Map tiles: © [CARTO](https://carto.com/attributions), © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors
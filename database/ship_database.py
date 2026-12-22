import os
import pandas as pd
import psycopg
import threading
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

connection = None
db_lock = threading.Lock()
load_dotenv()

# Create a connection to the Postgres database
def connect_to_db():
    global connection
    try:
        connection = psycopg.connect(os.environ['DATABASE_URL'])
        print("Connected to NaviCargo database")
    except psycopg.OperationalError:
        print("Database connection failed. Is Postgres.app running?")

# Create tables in the database according to the schema
def create_tables():
    with open("database/schema.sql", "r") as file:
        schema = file.read()
    with connection.transaction():
        with connection.cursor() as cur:
            cur.execute(schema)

# Remove journey information that is too old
def remove_old():
    cutoff_time = datetime.now(timezone.utc) - timedelta(hours=24)
    with db_lock:
        with connection.transaction():
            with connection.cursor() as cur:
                cur.execute("""DELETE FROM journey_information
                               WHERE last_seen <= %s""", (cutoff_time,))

# Load data about ports and countries into the database if the corresponding tables are empty
def load_reference_data():
    remove_old()
    with connection.transaction():
        with connection.cursor() as cur:
            cur.execute("""SELECT 1 FROM countries LIMIT 1""")
            if cur.fetchone() is None:
                with open(os.environ['COUNTRIES_CSV'], encoding='utf-8') as file:
                    with cur.copy("""COPY countries (country_code, name) 
                                     FROM STDIN WITH (FORMAT csv, HEADER true)""") as copy1:
                        copy1.write(file.read())
            cur.execute("""SELECT 1 FROM ports LIMIT 1""")
            if cur.fetchone() is None:
                with open(os.environ['PORTS_CSV'], encoding="utf-8") as file:
                    with cur.copy("""COPY ports (locode, port_name, country_code, latitude, longitude) 
                                     FROM STDIN WITH (FORMAT csv, HEADER true)""") as copy2:
                        copy2.write(file.read())

# Update the database based on data from Position Report messages
def position_report_update(data):
    with db_lock:
        with connection.transaction():
            with connection.cursor() as cur:
                for mmsi, values in data.items():
                    cur.execute("""INSERT INTO ship_information (mmsi, name, country_of_origin)
                                       VALUES (%s, %s, %s)
                                       ON CONFLICT (mmsi) DO NOTHING """,
                                (mmsi, values[6], values[7]))
                    cur.execute("""INSERT INTO journey_information (mmsi, latitude, longitude, speed, last_seen, 
                                   direction, rate_of_turn, navigation_status)
                                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                                   ON CONFLICT (mmsi) DO UPDATE SET
                                   latitude = EXCLUDED.latitude,
                                   longitude = EXCLUDED.longitude,
                                   speed = EXCLUDED.speed,
                                   direction = EXCLUDED.direction,
                                   rate_of_turn = EXCLUDED.rate_of_turn,
                                   navigation_status = EXCLUDED.navigation_status,
                                   last_seen = EXCLUDED.last_seen""",
                                (mmsi, values[0], values[1], values[2], values[8], values[3], values[4], values[5]))

# Update the database based on data from Ship Static Data messages
def ship_static_update(data):
    with db_lock:
        with connection.transaction():
            with connection.cursor() as cur:
                for mmsi, values in data.items():
                    cur.execute("""INSERT INTO ship_information (mmsi, name, ship_type, country_of_origin, length, width, imo, draught)
                                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                                   ON CONFLICT (mmsi) DO UPDATE SET
                                   name = COALESCE(EXCLUDED.name, ship_information.name),
                                   ship_type = COALESCE(EXCLUDED.ship_type, ship_information.ship_type),
                                   country_of_origin = COALESCE(EXCLUDED.country_of_origin, ship_information.country_of_origin),
                                   length = COALESCE(EXCLUDED.length, ship_information.length),
                                   width = COALESCE(EXCLUDED.width, ship_information.width),
                                   imo = COALESCE(EXCLUDED.imo, ship_information.imo),
                                   draught = COALESCE(EXCLUDED.draught, ship_information.draught)""",
                                (mmsi, values[0], values[1], values[2], values[3], values[4], values[5], values[6]))
                    cur.execute("""INSERT INTO journey_information (mmsi, raw_destination, destination_code, last_seen)
                                   VALUES (%s, %s, %s, %s)
                                   ON CONFLICT (mmsi) DO UPDATE SET
                                   raw_destination = EXCLUDED.raw_destination,
                                   destination_code = EXCLUDED.destination_code,
                                   last_seen = EXCLUDED.last_seen""",
                                (mmsi, values[7], values[8], values[9]))

# Update the database based on data from Static Data Report messages
def static_data_update(data):
    with db_lock:
        with connection.transaction():
            with connection.cursor() as cur:
                for mmsi, values in data.items():
                    cur.execute("""INSERT INTO ship_information (mmsi, name, ship_type, country_of_origin, length, width)
                                   VALUES (%s, %s, %s, %s, %s, %s)
                                   ON CONFLICT (mmsi) DO UPDATE SET
                                   name = COALESCE(EXCLUDED.name, ship_information.name),
                                   ship_type = COALESCE(EXCLUDED.ship_type, ship_information.ship_type),
                                   country_of_origin = COALESCE(EXCLUDED.country_of_origin, ship_information.country_of_origin),
                                   length = COALESCE(EXCLUDED.length, ship_information.length),
                                   width = COALESCE(EXCLUDED.width, ship_information.width)""",
                                (mmsi, values[0], values[1], values[2], values[3], values[4]))
                    cur.execute("""INSERT INTO journey_information (mmsi, last_seen)
                                   VALUES (%s, %s)
                                   ON CONFLICT (mmsi) DO UPDATE SET
                                   last_seen = EXCLUDED.last_seen""",
                                (mmsi, values[5]))

# Loads basic ship data from the database and return a DataFrame for use in the live map
def load_ships():
    with db_lock:
        with connection.transaction():
            with connection.cursor() as cur:
                cur.execute("""SELECT ship_information.mmsi, name, ship_type, country_of_origin, 
                               navigation_status, latitude, longitude, last_seen
                               FROM ship_information JOIN journey_information 
                               ON journey_information.mmsi = ship_information.mmsi
                               WHERE latitude IS NOT NULL AND longitude IS NOT NULL""")
                rows = cur.fetchall()
                columns = [col.name for col in cur.description]
                df = pd.DataFrame(rows, columns=columns)
    return df

def load_ship_information(mmsi):
    with db_lock:
        with connection.transaction():
            with connection.cursor() as cur:
                cur.execute("""SELECT ship_information.mmsi, ship_information.name, ship_type, country_of_origin, length, width, imo, draught,
                journey_information.latitude, journey_information.longitude, speed, last_seen, destination_code, direction, rate_of_turn, 
                navigation_status, port_name, ports.latitude AS port_lat, ports.longitude AS port_lon, countries.name AS destination_country
                               FROM ship_information LEFT JOIN journey_information ON journey_information.mmsi = ship_information.mmsi
                               LEFT JOIN ports ON journey_information.destination_code = ports.locode
                               LEFT JOIN countries ON ports.country_code = countries.country_code
                               WHERE ship_information.mmsi = %s""", (mmsi,))
                rows = cur.fetchone()
                if rows is None:
                    return None
                columns = [col.name for col in cur.description]
                ship = pd.Series(rows, index=columns)
    return ship
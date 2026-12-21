# Imports
from datetime import datetime, timezone, timedelta

import websocket
import json
import pandas as pd
import time
import os
import threading

from mmsi_to_country import get_country_from_mmsi
from database.ship_database import load_ships, position_report_update, ship_static_update, static_data_update, connect_to_db, \
    create_tables, load_reference_data
from ship_type_numbers import get_ship_type
from navigational_status import get_navigation_status
from destination import get_destination
from dotenv import load_dotenv

load_dotenv()
df_lock = threading.Lock()

OPENWATERS_URL = "wss://ais.openwaters.io/v0/stream"
USER_AGENT = "NaviCargo/1.0 (https://github.com/PaegannSridar/NaviCargo)"
REGIONS = {
    "north_sea_baltic": [[49, -6], [61, 27]],
    "mediterranean": [[31, -6], [45, 22]],
}

# Create database connection and create tables
connect_to_db()
create_tables()
load_reference_data()

# Load ships from the database into a DataFrame
ais_df = load_ships()
position_reports = {}
ship_static_messages = {}
static_data_messages = {}
# Global counter for number of messages
message_count = 0


# Called when a message is received
def on_message(ws, message):
    global message_count
    global ais_df
    global last_processed_time
    global position_reports, ship_static_messages, static_data_messages
    # print(message)

    data = json.loads(message)
    if "error" in data:
        print(f"Error: {data['error']}")
        return

    msg_type = data.get("MessageType")
    if msg_type == "SubscriptionConfirmation":
        print("Subscription confirmed")
        return

    should_upload = False

    with df_lock:
        message_count += 1
        # Call the respective subroutines to handle different types of messages
        if msg_type == "PositionReport":
            handle_position_report(data)
        elif msg_type == "ShipStaticData":
            handle_ship_static_data(data)
        elif msg_type == "StaticDataReport":
            handle_static_data_report(data)

        if message_count >= 300:
            position_reports2 = position_reports
            ship_static_messages2 = ship_static_messages
            static_data_messages2 = static_data_messages
            position_reports = {}
            ship_static_messages = {}
            static_data_messages = {}
            message_count = 0
            should_upload = True

    if should_upload:
        position_report_update(position_reports2)
        ship_static_update(ship_static_messages2)
        static_data_update(static_data_messages2)


# Handle PositionReport Messages
def handle_position_report(data):
    global ais_df
    global position_reports
    # Extract relevant data
    position_data = data.get("Message", {}).get("PositionReport", {})
    metadata = data.get("MetaData", {})
    mmsi = metadata.get("MMSI")
    lat = round(position_data.get("Latitude"), 4)
    lon = round(position_data.get("Longitude"), 4)
    speed = position_data.get("Sog")
    name = metadata.get("ShipName") or "Unknown Vessel"
    timestamp = pd.to_datetime(metadata.get("time_utc").rsplit(" ", 1)[0])
    direction = position_data.get("Cog")
    country = get_country_from_mmsi(mmsi)
    rate_of_turn = position_data.get("RateOfTurn")
    navigational_status = get_navigation_status(position_data.get("NavigationalStatus"))

    # Only fishing vessels can be engaged in fishing
    if navigational_status == "Engaged in fishing":
        ship_type = 'Fishing'
    else:
        ship_type = None

    # Update relevant row if MMSI exists in the Dataframe
    if mmsi in ais_df["mmsi"].values:
        ais_df.loc[ais_df['mmsi'] == mmsi, ["name", "latitude", "longitude", "navigation_status", "country_of_origin",
                                            "last_seen"]] = \
            [name, lat, lon, navigational_status, country, timestamp]

        if navigational_status == "Engaged in fishing":
            ais_df.loc[ais_df['mmsi'] == mmsi, ['ship_type']] = ['Fishing']
    # Add a new row if ship doesn't exist in the Dataframe and the maximum limit hasn't been reached
    elif ais_df.shape[0] < 15000:
        new_row = pd.DataFrame([[mmsi, name, ship_type, country, navigational_status, lat, lon, timestamp]],
                               columns=ais_df.columns)
        ais_df = pd.concat([ais_df, new_row], ignore_index=True)
    # Ass data to Position Report buffer to update the database
    position_reports[mmsi] = [lat, lon, speed, direction, rate_of_turn, navigational_status, name, country, timestamp]


# Handle ShipStaticData Messages
def handle_ship_static_data(data):
    global ais_df
    global ship_static_messages
    static_data = data.get("Message", {}).get("ShipStaticData", {})
    metadata = data.get("MetaData", {})
    mmsi = metadata.get("MMSI")
    lat = round(metadata.get("latitude"), 4)
    lon = round(metadata.get("longitude"), 4)
    ship_type = get_ship_type(static_data.get("Type"))
    name = static_data.get("Name") or "Unknown Vessel"
    timestamp = pd.to_datetime(metadata.get("time_utc").rsplit(" ", 1)[0])
    country = get_country_from_mmsi(mmsi)
    raw_destination = static_data.get("Destination")
    (destination_code, _, _) = get_destination(raw_destination, " ".join(country.split()[:-1])) \
        if ship_type not in ['Fishing', 'Towing', 'Tug Boat', 'Port Tender'] else (None, None, None)
    dimensions = static_data.get("Dimension")
    length = (dimensions.get("A") + dimensions.get("B")) or None
    width = (dimensions.get("C") + dimensions.get("D")) or None
    imo_number = static_data.get("ImoNumber") or None
    draught = static_data.get("MaximumStaticDraught") or None

    # Update relevant row if MMSI exists in the Dataframe
    if mmsi in ais_df["mmsi"].values:
        ais_df.loc[
            ais_df["mmsi"] == mmsi, ["name", "ship_type", "country_of_origin", "latitude", "longitude", "last_seen"]] = \
            [name, ship_type, country, lat, lon, timestamp]

    # Add a new row if ship doesn't exist in the Dataframe and the maximum limit hasn't been reached
    elif ais_df.shape[0] < 15000:
        new_row = pd.DataFrame([[mmsi, name, ship_type, country, None, lat, lon, timestamp]], columns=ais_df.columns)
        ais_df = pd.concat([ais_df, new_row], ignore_index=True)
    # Add data to Ship Static Data buffer to update the database
    ship_static_messages[mmsi] = [name, ship_type, country, length, width, imo_number, draught,
                                  raw_destination, destination_code, timestamp]


# Handle StaticDataReport Messages
def handle_static_data_report(data):
    global ais_df
    global static_data_messages
    static_data_report = data.get("Message", {}).get("StaticDataReport", {})
    metadata = data.get("MetaData", {})
    mmsi = metadata.get("MMSI")
    lat = round(metadata.get("latitude"), 4)
    lon = round(metadata.get("longitude"), 4)
    name = metadata.get("ShipName") or "Unknown Vessel"
    timestamp = pd.to_datetime(metadata.get("time_utc").rsplit(" ", 1)[0])
    country = get_country_from_mmsi(mmsi)
    ship_type = get_ship_type(static_data_report.get("ShipType"))
    dimensions = static_data_report.get("ReportB").get("Dimension")
    length = (dimensions.get("A") + dimensions.get("B")) or None
    width = (dimensions.get("C") + dimensions.get("D")) or None

    # Update relevant row if MMSI exists in the Dataframe
    if mmsi in ais_df["mmsi"].values:
        ais_df.loc[
            ais_df["mmsi"] == mmsi, ["name", "ship_type", "country_of_origin", "latitude", "longitude", "last_seen"]] = \
            [name, ship_type, country, lat, lon, timestamp]

    # Add a new row if ship doesn't exist in the Dataframe and the maximum limit hasn't been reached
    elif ais_df.shape[0] < 15000:
        new_row = pd.DataFrame([[mmsi, name, ship_type, country, None, lat, lon, timestamp]], columns=ais_df.columns)
        ais_df = pd.concat([ais_df, new_row], ignore_index=True)
    # Add data to Static Data Report buffer to update database
    static_data_messages[mmsi] = [name, ship_type, country, length, width, timestamp]


# Every hour, it checks for ships whose last message is too old
def remove_ships():
    global ais_df
    while True:
        try:
            with df_lock:
                ais_df = ais_df[ais_df["last_seen"] > datetime.now(timezone.utc) - timedelta(hours=24)]
        except Exception as e:
            print(e)
        time.sleep(3600)


# Error handlers
def on_error(ws, error):
    print("Error:", error)


# Shows that connection is closed
def on_close(ws, close_status_code, close_msg):
    print("Connection closed")


# Called when connection is opened
def make_on_open(box):
    def on_open(ws):
        print("Connected")
        subscribe_message = {
            "APIKey": os.environ["OPENWATERS_API_KEY"],
            "BoundingBoxes": [box],
            "FilterMessageTypes": ["PositionReport", "ShipStaticData", "StaticDataReport"]
        }
        ws.send(json.dumps(subscribe_message))

    return on_open


# WebSocket
def start_websocket(box):
    count = 0
    while True:
        try:
            ws = websocket.WebSocketApp(
                OPENWATERS_URL,
                header=[f"User-Agent: {USER_AGENT}"],
                on_open=make_on_open(box),
                on_message=on_message,
                on_error=on_error,
                on_close=on_close
            )
            ws.run_forever()
        except Exception as e:
            print("WebSocket error:", e)

        count = count + 1
        if count == 5:
            print("Trying to reconnect...")
            time.sleep(180)
            count = 0

        print("Reconnecting in 10 seconds...")
        time.sleep(10)


# Return DataFrame
def return_df():
    return ais_df

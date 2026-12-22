import dash
import plotly.graph_objects as go
import math
import pandas as pd
from dash import html, dcc
from datetime import datetime, timezone
from routing import calculate_eta
from emissions_calculations import emissions_per_km, emissions_factor
from database.ship_database import load_ship_information
from ship_type_numbers import get_ship_colour_from_name

dash.register_page(__name__, path_template="/ship/<mmsi>")

# Extract all ship information to be displayed on the page
def extract_ship_info(mmsi):
    ship = load_ship_information(mmsi)

    # Extract data
    name = ship["name"]
    ship_type = ship["ship_type"]
    colour = get_ship_colour_from_name(ship_type)
    lat = ship["latitude"]
    lon = ship["longitude"]
    country = ship["country_of_origin"]
    status = ship["navigation_status"]
    speed = ship["speed"]
    timestamp = ship["last_seen"]
    direction = ship["direction"]
    rate_of_turn = ship["rate_of_turn"]
    length = ship["length"]
    width = ship["width"]
    flag_emoji = country.split()[-1]
    imo_number = ship["imo"]
    draught = ship["draught"]
    destination_country = ship["destination_country"]
    destination_port = ship["port_name"]
    destination_lat = ship["port_lat"]
    destination_lon = ship["port_lon"]

    # Only if the destination is known can we try to get the distance and ETA
    if pd.notna(destination_lat) and pd.notna(destination_lon) and pd.notna(speed):
        try:
            destination_coordinates = (destination_lat, destination_lon)
            eta, distance = calculate_eta((lat,lon), destination_coordinates, speed)

            # If ETA is not 'Unavailable' then round it. The calculate ETA function either returns a float or 'Unavailable' if speed is 0
            if not isinstance(eta, str):
                eta = round(eta, 1)

            distance = round(distance)
            if distance <= 1:  # less than 1 km is considered as arrival at destination
                distance = "Destination reached"

        # If a distance could not be calculated then eta and distance are both unavailable
        except:
            eta = "Unavailable"
            distance = "Unavailable"
    else:
        eta = "Unavailable"
        distance = "Unavailable"

    try:
        # Find the total number of minutes since last message
        total_minutes = (datetime.now(timezone.utc) - timestamp).total_seconds() / 60
        hours_ago = math.floor(total_minutes / 60)
        minutes_ago = math.floor(total_minutes - hours_ago * 60)
        # Create a string that will display time in a nice format
        if total_minutes < 60:
            time_str = f"{minutes_ago} minutes ago"
        else:
            time_str = f"{hours_ago}h {minutes_ago}m ago"
    except:
        total_minutes = 'Unknown'
        time_str = 'Unknown'

    return (name, colour, country, ship_type, speed, status, lat, lon, timestamp, direction, rate_of_turn, length, width,
            flag_emoji, imo_number, draught, destination_country, destination_port, total_minutes, time_str, eta, distance)

# Defines and returns the page layout
def layout(mmsi):

    # Extract ship information from MMSI
    (name, colour, country, ship_type, speed, status, lat, lon, timestamp, direction, rate_of_turn, length, width,
     flag_emoji, imo_number, draught, destination_country, destination_port, total_minutes, time_str, eta, distance) = extract_ship_info(mmsi)

    # If the required information is available then calculate emissions
    if pd.notna(ship_type) and pd.notna(speed):
        emissions = emissions_per_km(ship_type, emissions_factor, speed, length, width)
    else:
        emissions = "Unavailable"

    # Defines the mini map to be shown in the left half of the page
    mini_map = dcc.Graph(id="mini-map",figure=go.Figure(go.Scattermap(lat=[lat], lon=[lon], mode="markers", marker=dict(size=9, color=colour),
                                                                         text=[name], hoverinfo="text")).update_layout(
        map_style="carto-voyager", map_zoom=6, map_center={"lat": lat, "lon": lon}, height=280, width=600, margin={"r": 0, "l": 0, "t": 0, "b": 0}),
                         config={"scrollZoom": True})

    # Returns the layout of the ship_info page
    return html.Div([
        # Title and image logo
        html.Div([
            html.Div([
                html.Img(src="/assets/NAVICARGO.png", style={"height": "20px", "margin-right": "5px"}),
                html.Div("NaviCargo",
                         style={"position": "absolute", "font-size": "15px", "top":"10px", "left": "30px", "font-weight": "550", "color": "#8b8b8b"})],
                style={"display": "flex", "flex-direction": "row"}),

            html.Div("More Ship Information",  style={"position": "absolute", "top": "10px", "right": "12px", "font-size": "9px",
                                                  "font-weight": 450, "color": "#8b8b8b"},)
        ], style={"display": "flex", "background-color": "white",}),
        # Header with ship name and MMSI
        html.Div([
            html.H2(f"{flag_emoji}  {name}"
                    if pd.notna(name) else "Unknown Vessel", style={"margin-bottom": "0px"}),
            html.Div(f"{ship_type} — MMSI {mmsi}" if pd.notna(ship_type) else f"MMSI {mmsi}", style={"color": "gray"}),
        ], style={"padding": "5px"}),

        html.Hr(),

        html.Div([
            # Mini map and summary
            html.Div([
                html.H4("Latest Position", style={"color":"#0474ce"}),
                mini_map,
                html.Div([
                    html.P([html.B("Latitude/Longitude: "), f"{lat}, {lon}"]),
                    html.P([html.B("Position received: "), f"{time_str}"] if (total_minutes != "Unknown" and total_minutes != 0)
                        else [html.B("Position received: "), "Just now"] if total_minutes == 0 else [html.B("Position received: "), "-"])
                ]),
                html.Br(),
                html.A("⬅ Back to Live Map", href="/", style={"font-weight": "bold", "font-size": "16px", "text-decoration": "none"}),
            ], style={"border": "2px solid #dfdfdf", "border-radius": "10px", "padding": "15px", "width": "600px","position": "absolute", "top": "130px",
                "left": "5px", "background-color": "white"}),


            # Middle and right section (Ship and AIS Details)
            html.Div([
                html.H4("Detailed AIS information", style={"margin-bottom": "15px", "color":"#0474ce"}),

                # A 2-column table layout. There are checks so that any empty or unknown information is displayed with a '-'
                html.Div([
                    html.Div("Speed", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{speed} kn" if pd.notna(speed) else "-", style={"font-weight": "500"}),
                    html.Div("Direction", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{direction}°" if pd.notna(direction) else "-", style={"font-weight": "500"}),
                    html.Div("Rate of Turn", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{rate_of_turn} °/min" if pd.notna(rate_of_turn) else "-", style={"font-weight": "500"}),
                    html.Div("Length", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{length} m" if pd.notna(length) else "-", style={"font-weight": "500"}),
                    html.Div("Width", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{width} m" if pd.notna(width) else "-", style={"font-weight": "500"}),
                    html.Div("Destination Country", style={"font-weight": "600", "color": "#555"}),
                    html.Div(destination_country if pd.notna(destination_country) else "-", style={"font-weight": "500"}),
                    html.Div("Destination Port", style={"font-weight": "600", "color": "#555"}),
                    html.Div(destination_port if pd.notna(destination_port) else "-", style={"font-weight": "500"}),
                    html.Div("IMO", style={"font-weight": "600", "color": "#555"}),
                    html.Div(imo_number if pd.notna(imo_number) else "-", style={"font-weight": "500"}),
                    html.Div("Draught", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{draught} m" if pd.notna(draught) else "-", style={"font-weight": "500"}),
                    html.Div("Last AIS Message", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{timestamp} ({time_str})", style={"font-weight": "500"})],
                    # Table-like layout styling
                    style={"display": "grid", "grid-template-columns": "170px auto", "row-gap": "12px"})],
                style={"border": "2px solid #dfdfdf", "border-radius": "10px", "padding": "15px", "width": "350px","position": "absolute", "top": "130px",
                "right": "5px", "background-color": "white"}),

            html.Div([
                html.H4("General Ship and Route Information", style={"margin-bottom": "15px", "color":"#0474ce"}),
                # A 2-column table layout
                html.Div([
                    html.Div("Name", style={"font-weight": "600", "color": "#555"}),
                    html.Div(name, style={"font-weight": "500"}),
                    html.Div("Country", style={"font-weight": "600", "color": "#555"}),
                    html.Div(country if pd.notna(country) else "-", style={"font-weight": "500"}),
                    html.Div("Ship Type", style={"font-weight": "600", "color": "#555"}),
                    html.Div(ship_type if pd.notna(ship_type) else "-", style={"font-weight": "500"}),
                    html.Div("MMSI", style={"font-weight": "600", "color": "#555"}),
                    html.Div(mmsi if pd.notna(mmsi) else "-", style={"font-weight": "500"}),
                    html.Div("Status", style={"font-weight": "600", "color": "#555"}),
                    html.Div(status if pd.notna(status) else "-", style={"font-weight": "500"}),
                    html.Div("ETA", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{eta} hours" if eta != "Unavailable" else eta, style={"font-weight": "500"}),
                    html.Div("Distance to Destination", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{distance} km" if isinstance(distance, int) == True else distance, style={"font-weight": "500"}),
                    html.Div("Estimated Emissions", style={"font-weight": "600", "color": "#555"}),
                    html.Div(f"{round(emissions/1000, 3)} t CO₂ per kilometer" if emissions != "Unavailable" else emissions, style={"font-weight": "500"})],
                    # Table-like layout styling
                    style={"display": "grid", "grid-template-columns": "170px auto", "row-gap": "12px"})],
            style={"border": "2px solid #dfdfdf", "border-radius": "10px", "padding": "15px", "width": "350px","position": "absolute", "top": "130px",
                "right": "403px", "background-color": "white"})
            ])])


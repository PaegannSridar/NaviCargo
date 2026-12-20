# Imports
import threading
import time
import logging
import pandas as pd
import dash
import plotly.graph_objects as go
import os
from dash import Dash, dcc, html, Input, Output, State, no_update
from routing import shortest_maritime_route, build_graph_knn
from emissions_calculations import emissions_per_km, emissions_factor, container_emissions
from dotenv import load_dotenv

from ship_database import connect_to_db, create_tables, load_reference_data

load_dotenv()
logging.getLogger().setLevel(logging.ERROR)

# Import websocket & dataframe functions
from ais_data import start_websocket, REGIONS

# Create Dash app
app = Dash(__name__, use_pages=True, suppress_callback_exceptions=True)
server = app.server

# App layout
app.layout = html.Div([
    dcc.Location(id="url"),
    dcc.Store(id="clicked-mmsi-store"),
    # Store login state
    dcc.Store(id="auth-store", storage_type="session"),
    dash.page_container
])
# Read ports CSV
locode_df = pd.read_csv(os.environ['PORTS_CSV'])
# Build a graph of maritime routes
graph = build_graph_knn('ais_nodes.csv')

# Import the function to display the route results
from pages.route_page import result_card

# When live_map sets clicked-mmsi-store (i.e. the user clicks on the ship marker), navigate to ship page
@app.callback(
    Output("url", "pathname", allow_duplicate=True),
    Input("clicked-mmsi-store", "data"),
    prevent_initial_call=True,
)
def navigate_to_ship(store_data):
    if not store_data:
        raise dash.exceptions.PreventUpdate
    return f"/ship/{store_data['mmsi']}"

# Clicking the button redirects the user to the route calculator page by changing the URL
@app.callback(
    Output("url", "pathname", allow_duplicate=True),
    Input("open-route-page", "n_clicks"),
    State("auth-store", "data"),
    prevent_initial_call=True
)
def go_to_route_page(n_clicks, auth_data):
    # Prevent callback from executing if the button was not clicked
    if not n_clicks:
        raise dash.exceptions.PreventUpdate

    # If not logged in, go to login page
    if auth_data is None:
        return "/login"

    # If logged in, go to the route page
    return "/route"

@app.callback(
    Output("url", "pathname", allow_duplicate=True),
    Input("open-login-page", "n_clicks"),
    prevent_initial_call=True
)
def go_to_login(n_clicks):
    if n_clicks:
        return "/login"
    return dash.no_update

# Adjust longitudes to avoid jumps across the International Date Line.
def unwrap_longitudes(lons):
    unwrapped = [lons[0]]
    for i in range(1, len(lons)):
        previous = unwrapped[-1]
        current = lons[i]
        difference = current - previous

        # If jump > 180°, shift the longitude by adding/subtracting 360°
        if difference > 180:
            current -= 360
        elif difference < -180:
            current += 360

        unwrapped.append(current)

    return unwrapped

@app.callback(
    Output("url", "pathname"),
    Input("auth-store", "data"),
    State("url", "pathname"),
    prevent_initial_call=True
)
def handle_login_redirect(auth_data, current_path):
    if auth_data and current_path == "/login":
        return "/"
    return dash.no_update

# Display the route on the map when the 'Calculate Route' button is clicked.
@app.callback(
    Output("route-map", "figure"),
    Output("info-box", "children"),
    Output("start-port", "style"),
    Output("end-port", "style"),
    Input("calculate-route", "n_clicks"),
    State("start-port", "value"),
    State("end-port", "value"),
    State("container-size", "value"),
    State("quantity", "value"),
    prevent_initial_call=True
)

# Function that displays the route and outputs route results
def update_route_map(n_clicks, start_port, end_port, container_size, quantity):

    # Border styles to update the filter boxes
    red_border = {"border": "2px solid red", "width": "250px"}
    normal_border = {"border": "1px solid lightgrey", "width": "250px"}

    # If user doesn't enter container type then default to a standard 20ft container
    if not container_size:
        container_size = "20ft GP"
    # If user doesn't enter quantity then default to 1 container
    if not quantity:
        quantity = 1

    # If start port is missing
    if not start_port and end_port:
        return no_update, no_update, red_border, normal_border

    # If end port is missing
    elif start_port and not end_port:
        return no_update, no_update, normal_border, red_border

    # If both ports are missing
    elif not start_port and not end_port:
        return no_update, no_update, red_border, red_border

    # Convert port names to coordinates
    start = tuple(locode_df.loc[locode_df["port_name"] == start_port][['latitude', 'longitude']].iloc[0])
    end   = tuple(locode_df.loc[locode_df["port_name"] == end_port][['latitude', 'longitude']].iloc[0])
    print(start, end)

    # Use the routing function
    path, dist = shortest_maritime_route(graph, start, end)

    # Extract lat/lon
    lats = [p[0] for p in path]
    raw_lons = [p[1] for p in path]

    lons = unwrap_longitudes(raw_lons)

    # Build map
    fig = go.Figure()

    # Add the path trace
    fig.add_trace(go.Scattermap(
        lon=lons,
        lat=lats,
        mode="lines",
        line=dict(width=2, color="red"),
        marker=dict(size=2, color="red"),
        hoverinfo='none'
    ))

    # Add START marker
    fig.add_trace(go.Scattermap(
        lat=[start[0]],
        lon=[start[1]],
        mode="markers",
        marker=dict(size=5, color="blue"),
        text=[start_port],
        hoverinfo="text"
    ))

    # Add END marker
    fig.add_trace(go.Scattermap(
        lat=[end[0]],
        lon=[end[1]],
        mode="markers",
        marker=dict(size=5, color="blue"),
        text=[end_port],
        hoverinfo="text"
    ))
    # Update layout: The centre of the map is the average of the coordinates that lie on the path
    fig.update_layout(
            margin={"r": 0, "t": 0, "l": 0, "b": 0},
            map_style='open-street-map',
            map_zoom=2,
            map_center=dict(lat=sum(lats) / len(lats),
                        lon=sum(lons) / len(lons)),
            showlegend=False)

    # Calculate emissions (which gives it in kg)
    total_emissions = emissions_per_km('Cargo', emissions_factor, 22) * dist

    # Calculate the part of the ship's emissions allocated to the users shipment
    shipment_emissions = container_emissions(container_size, float(quantity), float(total_emissions))

    time_hours = dist / 37  # total hours
    days = int(time_hours // 24)  # whole days
    hours = int(time_hours % 24)  # remaining hours

    start_code = tuple(map(lambda x: round(x,2), start))
    end_code = tuple(map(lambda x: round(x,2), end))

    card = result_card(
        start_code=str(start_code),
        start_name=start_port,
        end_code=str(end_code),
        end_name=end_port,
        distance_km=dist,
        days=days,
        hours=hours,
        emissions_tonnes=shipment_emissions/1000
    )

    # Convert emissions to tonnes before rounding both values
    return fig, card, normal_border, normal_border

if __name__ == "__main__":
    # Start one websocket stream per region
    for box in REGIONS.values():
        ws_thread = threading.Thread(target=start_websocket, args=(box,), daemon=True)
        ws_thread.start()
    # Small wait so some data can populate
    time.sleep(2)
    app.run(debug=True, use_reloader=False)

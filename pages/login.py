import dash
from dash import html, dcc, callback, Input, Output, State
from database.login_database import create_account, check_credentials
from email_validator import validate_email, EmailNotValidError

dash.register_page(__name__, path="/login")


# Checks if an email address is in the correct format
def check_email(email):
    try:
        result = validate_email(email, check_deliverability=True, timeout=10)
        return result.normalized
    except EmailNotValidError:
        return None



layout = html.Div([
    # Title and image logo
    html.Img(src="/assets/NAVICARGO.png",
             style={"height": "20px", "margin-right": "5px"}),
    html.Div("NaviCargo",
             style={"position": "absolute", "top": "10px", "left": "30px", "font-size": "15px", "font-weight": 550,
                    "color": "#8b8b8b"}),
    html.Div("Login/ Sign Up", style={"position": "absolute", "top": "10px", "right": "12px", "font-size": "9px",
                                      "font-weight": 450, "color": "#8b8b8b"}),
    html.Div([
        # Invisible box which can be used to display error messages such as invalid credentials
        html.Div(id="login-message", style={"marginTop": "10px", "color": "red"}),
        # Input for email. By using type="email", the browser automatically performs validation
        dcc.Input(id="email", placeholder="Email", type="email", style={"width": "100%", "marginBottom": "10px"}),
        # Input for password
        dcc.Input(id="password", placeholder="Password", type="password",
                  style={"width": "100%", "marginBottom": "10px"}),
        # Button to login
        html.Button("Login", id="login-btn",
                    style={"width": "100%", "marginBottom": "10px", "font-size": "20px", "background-color": "#2c2c2c",
                           "color": "white", "border": "none", "border-radius": "5px", "cursor": "pointer"}),
        # Button to sign up
        html.Button("Sign Up", id="signup-btn",
                    style={"width": "100%", "marginBottom": "10px", "font-size": "20px", "background-color": "#0474ce",
                           "color": "white", "border": "none", "border-radius": "5px", "cursor": "pointer"}),
        # Invisible box in which a login messages could be displayed
        html.Div(id="login-message2", style={"marginTop": "10px"}),
        # Link to go back to live map
        html.A("⬅ Back to Live Map", href="/", style={"font-weight": "bold", "font-size": "16px"})],
        style={"width": "300px", "margin": "auto", "marginTop": "120px"}), ])


@callback(
    Output("login-message", "children"),
    Output("login-message2", "children"),
    Output("auth-store", "data"),
    Input("login-btn", "n_clicks"),
    Input("signup-btn", "n_clicks"),
    State("email", "value"),
    State("password", "value"),
    prevent_initial_call=True
)
def authenticate(login_clicks, signup_clicks, email, password):
    # If neither button was clicked then stop the callback
    if login_clicks is None and signup_clicks is None:
        raise dash.exceptions.PreventUpdate

    if dash.ctx.triggered_id == "signup-btn" or dash.ctx.triggered_id == "login-btn":
        # Verifies that email and password was inputted
        if not email or not password:
            return "Missing email or password", "", None

    # SIGN UP
    if dash.ctx.triggered_id == "signup-btn":  # Checks which button triggered the callback
        email = check_email(email)
        # Checks for an invalid email format
        if email is None:
            return "Invalid email", "", None
        account_created = create_account(email, password)
        if account_created:
            return "", "Account created. Logged in.", {"email":email}
        else:
            return "User already exists", "", None

    # LOGIN
    email = check_email(email)
    logged_in = check_credentials(email, password)

    # If the record exists, the login is successful (display appropriate message and go back to the main page)
    if logged_in:
        return "", "Login successful", {"email": email}
    # Returns appropriate message if email or password is wrong and stays on the login page
    return "Invalid credentials", "", None

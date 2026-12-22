CREATE TABLE IF NOT EXISTS countries
(
    country_code CHAR(2) PRIMARY KEY,
    name         VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS ports
(
    locode       CHAR(5) PRIMARY KEY,
    port_name    VARCHAR(100),
    country_code CHAR(2) NOT NULL,
    latitude     DOUBLE PRECISION,
    longitude    DOUBLE PRECISION,
    FOREIGN KEY (country_code) REFERENCES countries (country_code)
);

CREATE TABLE IF NOT EXISTS ship_information
(
    mmsi              INTEGER PRIMARY KEY,
    name              VARCHAR(100),
    ship_type         VARCHAR(100),
    country_of_origin VARCHAR(100),
    length            REAL,
    width             REAL,
    imo               INTEGER,
    draught           REAL
);

CREATE TABLE IF NOT EXISTS journey_information
(
    mmsi              INTEGER PRIMARY KEY,
    latitude          DOUBLE PRECISION,
    longitude         DOUBLE PRECISION,
    speed             REAL,
    last_seen         TIMESTAMPTZ NOT NULL,
    raw_destination   VARCHAR(70),
    destination_code  VARCHAR(5),
    direction         REAL,
    rate_of_turn      REAL,
    navigation_status VARCHAR(70),
    FOREIGN KEY (mmsi) REFERENCES ship_information (mmsi),
    FOREIGN KEY (destination_code) REFERENCES ports (locode)
);

CREATE TABLE IF NOT EXISTS users
(
    email         TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL
);
import database.ship_database
from werkzeug.security import generate_password_hash, check_password_hash

from database import ship_database


# Inserts a new email and password into the database
# Password is hashed using scrypt before storing
def create_account(email, password):
    hashed_password = generate_password_hash(password)
    with ship_database.db_lock:
        with ship_database.connection.transaction():
            with ship_database.connection.cursor() as cur:
                cur.execute("""SELECT 1 FROM users WHERE email = %s""", (email,))
                if cur.fetchone() is not None:
                    return False
                else:
                    cur.execute("""INSERT INTO users (email, password_hash)
                                   VALUES (%s, %s)""", (email, hashed_password))
                    return True

# Checks whether the credentials given match the ones stored in the database
def check_credentials(email, password):
    with ship_database.db_lock:
        with ship_database.connection.transaction():
            with ship_database.connection.cursor() as cur:
                cur.execute("""SELECT password_hash FROM users
                               WHERE email = %s""", (email,))
                row = cur.fetchone()
                if row is None:
                    return False
                else:
                    password_hash = row[0]
    return check_password_hash(password_hash, password)
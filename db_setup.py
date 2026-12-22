import sqlite3
import hashlib
from datetime import date

DB_PATH = 'xg_calculator.db'

def get_connection():
    connection = sqlite3.connect(DB_PATH)
    create_tables(connection)
    return connection

def create_tables(connection):
    connection.execute(''' CREATE TABLE IF NOT EXISTS Users  
            (UserID INTEGER PRIMARY KEY AUTOINCREMENT,   
             First_Name TEXT NOT NULL, 
             Last_Name TEXT NOT NULL,
             Organisation TEXT,
             Email TEXT NOT NULL UNIQUE,
             Password TEXT NOT NULL,
             Creation_Date TEXT NOT NULL);   
             ''')

    connection.execute(''' CREATE TABLE IF NOT EXISTS Previous_Simulations  
            (SimulationID INTEGER PRIMARY KEY AUTOINCREMENT,   
             Date TEXT NOT NULL, 
             Best_xG REAL NOT NULL,
             Simulation_Name TEXT NOT NULL,
             File_Path TEXT NOT NULL,
             UserID INTEGER NOT NULL,
             FOREIGN KEY (UserID) REFERENCES Users(UserID));   
             ''')

    connection.commit()


# ---------- passwords: never store the real password, only its hash ----------
def hash_password(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


# ---------- the two database actions the login / create account screens need ----------
def add_user(connection, first_name, last_name, organisation, email, password):
    """Returns True if the account was created, False if that email is already registered."""
    try:
        connection.execute(
            'INSERT INTO Users (First_Name, Last_Name, Organisation, Email, Password, Creation_Date) '
            'VALUES (?, ?, ?, ?, ?, ?)',
            (first_name, last_name, organisation, email.lower(), hash_password(password),
             date.today().isoformat()))
        connection.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def delete_user(connection, user_id):
    """Deletes the user and their saved simulations. Returns True if a user was deleted."""
    connection.execute('DELETE FROM Previous_Simulations WHERE UserID = ?', (user_id,))
    cursor = connection.execute('DELETE FROM Users WHERE UserID = ?', (user_id,))
    connection.commit()
    return cursor.rowcount > 0




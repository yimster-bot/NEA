import json
import os
from datetime import date, datetime

class Manage_Simulation:
    # the ORDER BY for each sort mode; SQL can't take ORDER BY as a ? parameter,
    # so only these fixed strings can ever be put into the query
    __SORT_ORDERS = {
        'date': 'Date DESC, SimulationID DESC',
        'name': 'Simulation_Name COLLATE NOCASE ASC',
        'xg': 'Best_xG DESC',
    }

    def __init__(self, save_directory, db_connection, current_user):
        self.__save_directory = save_directory
        self.__db_connection = db_connection
        self.__current_user = current_user

    def save_simulation(self, results_data, name):
        # writes the results to a JSON file and records it in the database, returns the file path
        os.makedirs(self.__save_directory, exist_ok=True)
        user_id = self.__current_user.get_userID()
        # the user ID and time make every file name unique
        file_name = f'{user_id}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        file_path = os.path.join(self.__save_directory, file_name)

        results_data['name'] = name
        with open(file_path, 'w') as file:
            json.dump(results_data, file, indent=4)

        best_xg = max(results_data['xg_results'].values())
        self.__db_connection.execute(
            'INSERT INTO Previous_Simulations (Date, Best_xG, Simulation_Name, File_Path, UserID) '
            'VALUES (?, ?, ?, ?, ?)',
            (date.today().isoformat(), best_xg, name, file_path, user_id))
        self.__db_connection.commit()
        return file_path

    def load_simulation(self, file_path):
        # reads a saved simulation back into the same dictionary it was saved from
        with open(file_path) as file:
            return json.load(file)

    def list_simulations(self, sort_mode='date'):
        # returns the current user's simulations as (SimulationID, Simulation_Name, Date, Best_xG, File_Path)
        # sort_mode is 'date' (newest first), 'name' (A to Z) or 'xg' (highest first)
        if sort_mode not in self.__SORT_ORDERS:
            sort_mode = 'date'
        return self.__db_connection.execute(
            'SELECT SimulationID, Simulation_Name, Date, Best_xG, File_Path FROM Previous_Simulations '
            'WHERE UserID = ? ORDER BY ' + self.__SORT_ORDERS[sort_mode],
            (self.__current_user.get_userID(),)).fetchall()

    def rename_simulation(self, file_path, new_name):
        # changes the name in both the database and the JSON file, so they always match
        self.__db_connection.execute(
            'UPDATE Previous_Simulations SET Simulation_Name = ? WHERE File_Path = ? AND UserID = ?',
            (new_name, file_path, self.__current_user.get_userID()))
        self.__db_connection.commit()
        results_data = self.load_simulation(file_path)
        results_data['name'] = new_name
        with open(file_path, 'w') as file:
            json.dump(results_data, file, indent=4)

    def delete_simulation(self, SimulationID):
        pass

    def validate_filepath(self, file_path):
        pass
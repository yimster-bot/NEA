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

    def save_simulation(self, simulation, xg_results, shot_details, name):
        pass

    def load_simulation(self, file_path):
        pass

    def list_simulations(self, sort_mode='date'):
        # returns the current user's simulations as (SimulationID, Simulation_Name, Date, Best_xG, File_Path)
        # sort_mode is 'date' (newest first), 'name' (A to Z) or 'xg' (highest first)
        if sort_mode not in self.__SORT_ORDERS:
            sort_mode = 'date'
        return self.__db_connection.execute(
            'SELECT SimulationID, Simulation_Name, Date, Best_xG, File_Path FROM Previous_Simulations '
            'WHERE UserID = ? ORDER BY ' + self.__SORT_ORDERS[sort_mode],
            (self.__current_user.get_userID(),)).fetchall()

    def delete_simulation(self, SimulationID):
        pass

    def validate_filepath(self, file_path):
        pass
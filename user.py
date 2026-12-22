from db_setup import hash_password, add_user

class User:
    def __init__(self, db_connection):
        self.__db_connection = db_connection
        self.__userID = None
        self.__name = None
        self.__email = None
        self.__password_hash = ''
        self.__is_logged_in = False

    def get_name(self):
        return self.__name

    def get_userID(self):
        return self.__userID

    def get_email(self):
        return self.__email

    def get_is_logged_in(self):
        return self.__is_logged_in

    def create_account(self, first_name, last_name, organisation, email, password):
        # adds a new account to the Users table, then logs into it
        # returns an error message, or None if the account was created
        if not add_user(self.__db_connection, first_name, last_name, organisation, email, password):
            return 'This email already has an account'
        if not self.login(email, password):
            return 'Account could not be created, please try again'
        return None

    def login(self, email, password):
        # looks up the account by email, then checks the password with verify_password()
        # returns True and fills in the user's details if they match, otherwise False
        row = self.__db_connection.execute(
            'SELECT UserID, First_Name, Last_Name, Email, Password FROM Users WHERE Email = ?',
            (email.lower(),)).fetchone()
        if row is None:
            return False

        self.__password_hash = row[4]
        if not self.verify_password(password):
            self.__password_hash = ''
            return False

        self.__userID = row[0]
        self.__name = row[1] + ' ' + row[2]
        self.__email = row[3]
        self.__is_logged_in = True
        return True

    def verify_password(self, input_password):
        # hashes the entered password and compares it to the stored hash, so the real password is never compared
        return hash_password(input_password) == self.__password_hash

    def logout(self):
        # clears the user's details from memory
        self.__userID = None
        self.__name = None
        self.__email = None
        self.__password_hash = ''
        self.__is_logged_in = False
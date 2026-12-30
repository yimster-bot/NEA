import re
import sys
import tkinter as tk
from tkinter import ttk
from user import User
from pitch import Pitch
from defenders import Defender_Render
from player import Player
from simulation_input import Simulation_Input
from xg_model import xG_Model
from feature_calculation import Feature_Calculation
from manage_simulation import Manage_Simulation
from db_setup import get_connection
from results_display import Results_Display

#Input validation for the login screen and create account screen are defined outside the class because it can be recycled for both pages
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")


def email_error(email):
    #checks if the email entered is valid or not
    if len(email) > 254 or '..' in email or not EMAIL_PATTERN.match(email) :
        return 'Please enter a valid email'
    return None


def password_error(password):
    # for creating account, checks whether the password fits the requirements
    missing = []
    if len(password) < 8: missing.append('8+ characters')
    if not any(c.isalpha() for c in password): missing.append('a letter')
    if not any(c.isdigit() for c in password): missing.append('a number')
    if not any(not c.isalnum() and not c.isspace() for c in password): missing.append('a symbol')
    return ('Password needs: ' + ', '.join(missing)) if missing else None


class Application:
    def __init__(self):
        self.__root = None
        self.__container = None
        self.__current_user = None # User attribute
        self.__pitch = Pitch() # Pitch attribute
        self.__simulation = None # Simulation_Input for the play being built
        self.__model = xG_Model('model.pkl') # XGModel, loaded once at startup
        self.__calculator = Feature_Calculation('scaler.pkl') # FeatureCalculation, loaded once at startup
        self.__renderer = None # DefenderRender, built once self.pitch exists
        self.__manager = None # ManageSimulation
        self.__display = None # ResultsDisplay, built per results screen
        self.__db_connection = None
        self.__xg_results = None

        # main colours and design of the application
        self.__colour1 = '#F9F9F9'
        self.__colour2 = '#129439'
        self.__colour2_dark = '#0C6E2A'
        self.__text = '#14201A'
        self.__muted = '#66756B'
        self.__border = '#DDE3DF'
        self.__error = '#C62828'
        self.__font = 'Helvetica Neue' if sys.platform == 'darwin' else 'Helvetica'
        self.__hand = 'pointinghand' if sys.platform == 'darwin' else 'hand2'

    def start(self):
        # Loads model and scaler, initialises the tkinter root window and navigates to the login screen
        self.__root = tk.Tk()
        self.__root.title('xG Calculator')
        self.__root.geometry('420x520')
        self.__root.minsize(360, 460)
        self.__root.resizable(True, True)
        self.__root.configure(bg=self.__colour1)
        self.__db_connection = get_connection()
        self.__container = tk.Frame(self.__root, bg=self.__colour1)
        self.__container.pack(fill='both', expand=True)
        self.__model.load_model()
        self.__calculator.load_scaler()
        self.login_screen()
        self.__root.mainloop()

    # helper methods

    def clear_container(self):
        # Destroys every widget currently in self.container
        # Called at the top of every screen method
        for widget in self.__container.winfo_children():
            widget.destroy()

    # reusable widgets to the style of the application
    def __entry(self, parent, show=None):
        return tk.Entry(parent, show=show or '', font=(self.__font, 14), bg='white', fg=self.__text,
                        relief='flat', bd=0, highlightthickness=1, highlightbackground=self.__border,
                        highlightcolor=self.__colour2, insertbackground=self.__text)

    def __button(self, parent, text, command):
        btn = tk.Label(parent, text=text, font=(self.__font, 14, 'bold'), bg=self.__colour2,
                       fg='white', pady=10, cursor=self.__hand)
        btn.bind('<Button-1>', lambda event: command())
        btn.bind('<Enter>', lambda event: btn.configure(bg=self.__colour2_dark))
        btn.bind('<Leave>', lambda event: btn.configure(bg=self.__colour2))
        return btn

    def __dropdown(self, parent, options, default=None, command=None):
        combo = ttk.Combobox(parent, values=options, state='readonly', font=(self.__font, 14), cursor=self.__hand)
        combo.set(default or 'Select option')

        if command:
            combo.bind('<<ComboboxSelected>>', lambda event: command(combo.get()))

        return combo  # Already has a built-in .get() method!

    def __help_button(self, parent, help_text):
        # '?' button that opens and closes a popup showing help_text underneath it
        help_label = tk.Label(parent, text='?', font=(self.__font, 18), bg=self.__colour1,
                              fg=self.__colour2, width=2, cursor=self.__hand)
        popup = None

        def toggle_popup():
            nonlocal popup
            # if the popup is already open, close it
            if popup is not None and popup.winfo_exists():
                popup.destroy()
                return

            root = self.__container.winfo_toplevel()
            popup = tk.Toplevel(root, bg=self.__colour1)
            popup.title('Help')
            # keeps the popup attached to and above the main window so it doesn't hide behind it when fullscreen
            popup.transient(root)
            popup.attributes('-topmost', True)

            # positions it directly below the help button; only the position is set, so the
            # window grows to fit however much text it is given
            x = help_label.winfo_rootx() - 260
            y = help_label.winfo_rooty() + help_label.winfo_height() + 5
            popup.geometry(f'+{x}+{y}')

            tk.Label(popup, text=help_text, wraplength=260, justify='left',
                     bg=self.__colour1, fg=self.__text).pack(pady=15, padx=15)

        # closes the popup if the screen changes while it is still open
        def close_popup(event):
            if popup is not None and popup.winfo_exists():
                popup.destroy()

        help_label.bind('<Button-1>', lambda event: toggle_popup())
        help_label.bind('<Enter>', lambda event: help_label.configure(bg=self.__border))
        help_label.bind('<Leave>', lambda event: help_label.configure(bg=self.__colour1))
        help_label.bind('<Destroy>', close_popup)
        return help_label

    def __set_window_size(self, width, height):
        screen_width = self.__root.winfo_screenwidth()
        screen_height = self.__root.winfo_screenheight()
        # never makes the window bigger than the screen (leaves room for the menu bar and dock)
        width = min(width, screen_width)
        height = min(height, screen_height - 80)
        # works out the position that puts the window in the middle of the screen
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        self.__root.geometry(f'{width}x{height}+{x}+{y}')

    def __calculate_xg(self, simulation):
        # works out the xG for every allowed body part, using the trained model
        shooter = simulation.get_st_pos()
        goalkeeper = simulation.get_gk_pos()
        distance = self.__calculator.calculate_distance(shooter)
        angle = self.__calculator.calculate_angle(shooter)
        gk_distance = self.__calculator.calculate_gk_distance(shooter, goalkeeper)
        norm_distance, norm_angle, norm_gk = self.__calculator.normalise_features(distance, angle, gk_distance)

        xg_results = {}
        for body_part in simulation.get_body_parts():
            vector = self.__calculator.build_feature_vector(
                norm_distance, norm_angle, norm_gk,
                simulation.get_delivery_type(), simulation.get_defender_shape(),
                simulation.get_event_type(), body_part)
            xg_results[body_part] = self.__model.predict(vector)
        return {'name': name,
                'simulation': simulation.to_dict(),
                'xg_results': xg_results,
                'shot_details': {'distance': distance, 'angle': angle, 'gk_distance': gk_distance}}

    def __start_session(self, user):
        # stores the logged in user and makes the simulation manager for them
        # called after a successful login or account creation
        self.__current_user = user
        self.__manager = Manage_Simulation('simulations', self.__db_connection, user)

    # ---------- screens ----------

    def logout(self):
        # logs the user out, forgets their simulation manager and returns to the login screen
        self.__current_user.logout()
        self.__current_user = None
        self.__manager = None
        self.__root.minsize(360, 460)
        self.__set_window_size(420, 520)
        self.login_screen()

    def login_screen(self):
        self.clear_container()
        card = tk.Frame(self.__container, bg=self.__colour1)
        card.place(relx=0.5, rely=0.5, anchor='center', relwidth=0.8)

        #adds heading and title text
        tk.Label(card, text='xG Calculator', font=(self.__font, 24, 'bold'),
                 bg=self.__colour1, fg=self.__colour2).pack(pady=(0, 4))
        tk.Label(card, text='Log in to continue', font=(self.__font, 12),
                 bg=self.__colour1, fg=self.__muted).pack(pady=(0, 20))

        #entry boxes
        tk.Label(card, text='Email', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        email_entry = self.__entry(card)
        email_entry.pack(fill='x', ipady=6, pady=(2, 12))

        tk.Label(card, text='Password', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        password_entry = self.__entry(card, show='•')
        password_entry.pack(fill='x', ipady=6, pady=(2, 8))

        #label for when verification error comes up, above the login button
        error_label = tk.Label(card, text='', font=(self.__font, 11), bg=self.__colour1,
                               fg=self.__error, wraplength=300, justify='left', anchor='w')
        error_label.pack(fill='x', pady=(0, 8))

        #This function is run when login button is pressed, to validate what the user enters
        def attempt_login():
            email = email_entry.get().strip()
            password = password_entry.get()
            #if a field is empty an error message is returned
            if not email or not password:
                error_label.config(text='Fields cannot be empty')
                return
            #checks for email errors, if there is an error, message is displayed accordingly
            problem = email_error(email)
            if problem:
                error_label.config(text=problem)
                return
            #if passed the two tests before, makes a User object and tries to log in with the details entered
            user = User(self.__db_connection)
            try:
                logged_in = user.login(email, password)
            #if there is a connection problem with the database, will display error message
            except Exception as error:
                print('LOGIN ERROR:', repr(error))
                error_label.config(text='Could not reach the database, please try again')
                return
            #if User with matching email and password not found, will display error message
            if not logged_in:
                error_label.config(text='Invalid email or password')
                return
            self.__start_session(user)
            self.__set_window_size(1280, 800)
            self.general_loading_screen('Login successful, loading home page', self.home_screen) #displays successful message and switches screen

        #login button
        login_button = self.__button(card, 'Log in', attempt_login)
        login_button.pack(fill='x', pady=(0, 14))
        #label for create account screen, users who do not have an account clicks this which links to the create account page
        create_account_button = tk.Label(card, text="Don't have an account? Create one",
                                         font=(self.__font, 11, 'underline'), bg=self.__colour1,
                                         fg=self.__colour2, cursor=self.__hand)
        create_account_button.pack()
        create_account_button.bind('<Button-1>', lambda event: self.create_account_screen())

        #allows user to log in by pressing the enter button on the keyboard as well as pressing the 'log in' button
        for entry in (email_entry, password_entry):
            entry.bind('<Return>', lambda event: attempt_login())

        #Automatically places the blinking text cursor in the email input box as soon as it loads
        #Allows the user to type immediately without clicking first
        email_entry.focus_set()


    def create_account_screen(self):
        #Sets frame for screen and clears all widgets from the screen
        self.clear_container()
        card = tk.Frame(self.__container, bg=self.__colour1)
        card.place(relx=0.5, rely=0.5, anchor='center', relwidth=0.8)

        # adds heading and title text
        tk.Label(card, text='xG Calculator', font=(self.__font, 24, 'bold'),
                 bg=self.__colour1, fg=self.__colour2).pack(pady=(0, 4))
        tk.Label(card, text='Create account to continue', font=(self.__font, 12),
                 bg=self.__colour1, fg=self.__muted).pack(pady=(0, 12))

        # first name and last name side by side
        name_row = tk.Frame(card, bg=self.__colour1)
        name_row.pack(fill='x')
        name_row.columnconfigure((0, 1), weight=1, uniform='name')

        fname_frame = tk.Frame(name_row, bg=self.__colour1)
        fname_frame.grid(row=0, column=0, sticky='ew', padx=(0, 6))
        tk.Label(fname_frame, text='First Name', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        fname_entry = self.__entry(fname_frame)
        fname_entry.pack(fill='x', ipady=6, pady=(2, 12))

        lname_frame = tk.Frame(name_row, bg=self.__colour1)
        lname_frame.grid(row=0, column=1, sticky='ew', padx=(6, 0))
        tk.Label(lname_frame, text='Last Name', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        lname_entry = self.__entry(lname_frame)
        lname_entry.pack(fill='x', ipady=6, pady=(2, 12))

        # organisation
        tk.Label(card, text='Organisation (optional)', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        organisation_entry = self.__entry(card)
        organisation_entry.pack(fill='x', ipady=6, pady=(2, 12))

        # email
        tk.Label(card, text='Email', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        email_entry = self.__entry(card)
        email_entry.pack(fill='x', ipady=6, pady=(2, 12))

        # password and re-enter password side by side
        password_row = tk.Frame(card, bg=self.__colour1)
        password_row.pack(fill='x')
        password_row.columnconfigure((0, 1), weight=1, uniform='password')

        password_frame = tk.Frame(password_row, bg=self.__colour1)
        password_frame.grid(row=0, column=0, sticky='ew', padx=(0, 6))
        tk.Label(password_frame, text='Password', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        password_entry = self.__entry(password_frame, show='•')
        password_entry.pack(fill='x', ipady=6, pady=(2, 12))

        repassword_frame = tk.Frame(password_row, bg=self.__colour1)
        repassword_frame.grid(row=0, column=1, sticky='ew', padx=(6, 0))
        tk.Label(repassword_frame, text='Re-enter Password', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x')
        repassword_entry = self.__entry(repassword_frame, show='•')
        repassword_entry.pack(fill='x', ipady=6, pady=(2, 12))

        # label for when verification error comes up, above the button
        error_label = tk.Label(card, text='', font=(self.__font, 11), bg=self.__colour1,
                               fg=self.__error, wraplength=300, justify='left', anchor='w')
        error_label.pack(fill='x', pady=(0, 8))


        #validation function for account creation screen
        def attempt_create_account():
            email = email_entry.get().strip()
            password = password_entry.get()
            repassword = repassword_entry.get()
            fname = fname_entry.get()
            lname = lname_entry.get()
            organisation = organisation_entry.get()

            #check empty fields
            if not email or not password or not repassword or not fname or not lname:
                error_label.config(text='Mandatory fields cannot be empty')
                return

            # checks for email errors, if there is an error, message is displayed accordingly
            email_problem = email_error(email)
            if email_problem:
                error_label.config(text=email_problem)
                return

            # checks for password errors, if there is an error, message is displayed accordingly
            password_problem = password_error(password)
            if password_problem:
                error_label.config(text=password_problem)
                return

            # checks if passwords match, if they do not match, message is displayed accordingly
            if password!=repassword:
                error_label.config(text='Passwords not matching')
                return

            # makes a User object and creates the account, which also logs into it
            # create_account returns an error message if the email is already used, otherwise None
            user = User(self.__db_connection)
            try:
                problem = user.create_account(fname, lname, organisation, email, password)
            # if there is a connection problem with the database, will display error message
            except Exception as error:
                print('CREATE ACCOUNT ERROR:', repr(error))
                error_label.config(text='Could not reach the database, please try again')
                return
            if problem:
                error_label.config(text=problem)
                return
            self.__start_session(user)
            self.__set_window_size(1280, 800)
            self.general_loading_screen('Account creation successful, loading home page', self.home_screen)

        # login button
        create_account_button = self.__button(card, 'Create Account', attempt_create_account)
        create_account_button.pack(fill='x', pady=(0, 14))

        # allows user to log in by pressing the enter button on the keyboard as well as pressing the 'log in' button
        for entry in (email_entry, password_entry, repassword_entry, fname_entry, lname_entry, organisation_entry):
            entry.bind('<Return>', lambda event: attempt_create_account())
        fname_entry.focus_set()


    def home_screen(self):
        # Sets frame for screen and clears all widgets from the screen
        self.clear_container()

        #dimensions for sidebar so when expanded and collapsed the width is constant
        expanded_width = 200
        collapsed_width = 56

        #making the sidebar
        sidebar = tk.Frame(self.__container, bg=self.__colour1, width=expanded_width,
                           highlightthickness=1, highlightbackground=self.__border)
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)  # stops the sidebar shrinking to fit its contents, so the width set above is kept

        #content next to the sidebar, so files display
        main_content = tk.Frame(self.__container, bg=self.__colour1)
        main_content.pack(side='right', fill='both', expand=True)

        # sidebar state, starts expanded
        is_expanded = True
        nav_text_labels = []  # text next to each icon, hidden when the sidebar is collapsed

        #function to toggle the sidebar
        def toggle_sidebar(event=None):
            #uses nonlocal so is_expanded can be changed within this function
            nonlocal is_expanded

            if is_expanded:
                #modifies sidebar width
                sidebar.configure(width=collapsed_width)

                #for each label in nav_text_labels, code unpacks it so it is not displayed
                for label in nav_text_labels:
                    label.pack_forget()
            else:
                # modifies sidebar width
                sidebar.configure(width=expanded_width)

                # for each label in nav_text_labels, it individually packed
                for label in nav_text_labels:
                    label.pack(side='left', fill='x')
            # toggles is_expanded
            is_expanded = not is_expanded

        # toggle button
        toggle_button = tk.Label(sidebar, text='☰', font=(self.__font, 22, 'bold'), bg=self.__colour1,
                                 fg=self.__colour2, cursor=self.__hand, width=2)
        toggle_button.pack(anchor='w', padx=8, pady=(10, 16))
        toggle_button.bind('<Button-1>', toggle_sidebar)
        toggle_button.bind('<Enter>', lambda event: toggle_button.configure(fg=self.__colour2_dark))
        toggle_button.bind('<Leave>', lambda event: toggle_button.configure(fg=self.__colour2))

        # creates one sidebar button made of an icon and its text
        def nav_item(icon, text, command):
            #container frame for the navigation items
            item = tk.Frame(sidebar, bg=self.__colour1, cursor=self.__hand)
            item.pack(fill='x', pady=2)

            # label for icons, aligned to the left of the sidebar
            icon_label = tk.Label(item, text=icon, font=(self.__font, 18), bg=self.__colour1,
                                  fg=self.__colour2, width=2)
            icon_label.pack(side='left', padx=(8, 10), pady=8)

            # label for text next to the icons
            text_label = tk.Label(item, text=text, font=(self.__font, 13, 'bold'), bg=self.__colour1,
                                  fg=self.__text, anchor='w')
            text_label.pack(side='left', fill='x')

            # keeps track of every label in the navigation menu
            nav_text_labels.append(text_label)

            # groups all the child components so it is easier to design screen components
            parts = (item, icon_label, text_label)

            #sets a centralised background colour for each part so looks unified
            def set_background(colour):
                for part in parts:
                    part.configure(bg=colour)

            # binds every part so clicking or hovering anywhere on the button works
            for part in parts:
                part.bind('<Button-1>', lambda event: command())
                part.bind('<Enter>', lambda event: set_background(self.__border))
                part.bind('<Leave>', lambda event: set_background(self.__colour1))

        #making each label with lambdas so the loading screen function does not run right away
        nav_item('⌂', 'Home', lambda: self.general_loading_screen('Loading home page', self.home_screen))
        nav_item('+', 'New Simulation', lambda: self.general_loading_screen('Loading simulation creation page', self.new_simulation_screen))
        nav_item('⇄', 'Compare', lambda: self.general_loading_screen('Loading comparison page', self.comparison_screen))
        nav_item('⚙', 'Settings', lambda: self.general_loading_screen('Loading settings', self.settings_screen))
        nav_item('⎋', 'Log out', self.logout)

        #display titles for recent sim section
        #gets all of the current user's simulations, newest first, from the simulation manager
        #the first four are the most recent, shown in the recently saved section
        simulations = self.__manager.list_simulations('date')
        recents = simulations[:4]
        tk.Label(main_content, text=' ', font=(self.__font, 5, 'bold'),
                 bg=self.__colour1, fg=self.__colour2, anchor='w').pack(fill='x', padx=20)
        tk.Label(main_content, text='Home page', font=(self.__font, 24, 'bold'),
                 bg=self.__colour1, fg=self.__colour2, anchor='w').pack(fill='x', padx=20, pady=(0, 4))
        tk.Label(main_content, text='Recently saved', font=(self.__font, 20),
                 bg=self.__colour1, fg=self.__muted, anchor='w').pack(fill='x', padx=20, pady=(0, 12))

        #checks if no records exist in the database and then prints no recently saved simulations
        if len(recents) == 0:
            tk.Label(main_content, text='No recently saved simulations', font=(self.__font, 15),
                     bg=self.__colour1, fg=self.__muted, anchor='w').pack(fill='x', padx=20, pady=(0, 12))
        else:
            # frame container to hold grid for recent items
            recents_row = tk.Frame(main_content, bg=self.__colour1)
            recents_row.pack(fill='x', padx=15)

            # configure equal-width columns that expand proportionally across the row
            recents_row.columnconfigure((0,1,2,3), weight=1, uniform='recent')

            # Iterate over the recent simulations and build widgets for each one
            for column, (simulation_id, name, saved_date, best_xg, file_path) in enumerate(recents):
                sim_box = tk.Frame(recents_row, bg='white', highlightthickness=1,
                                   highlightbackground=self.__border, cursor=self.__hand)
                sim_box.grid(row=0, column=column, sticky='nsew', padx=5, pady=(0, 10))
                name_label = tk.Label(sim_box, text=name, font=(self.__font, 15, 'bold'), bg='white',
                                      fg=self.__text, anchor='w')
                name_label.pack(fill='x', padx=9, pady=(12, 2))

                #displays date and best xG
                info_label = tk.Label(sim_box, text=f'Saved {saved_date}  ·  Best xG: {best_xg:.2f}',
                                      font=(self.__font, 12), bg='white', fg=self.__muted, anchor='w', width=1)
                info_label.pack(fill='x', padx=9, pady=(0, 12))

                # binds every part of the box so clicking anywhere opens that simulation
                for part in (sim_box, name_label, info_label):
                    part.bind('<Button-1>', lambda event, path=file_path: self.general_loading_screen
                    ('Loading selected simulation', lambda: self.results_screen(path)))
                    part.bind('<Enter>', lambda event, box=sim_box: box.configure(highlightbackground=self.__colour2))
                    part.bind('<Leave>', lambda event, box=sim_box: box.configure(highlightbackground=self.__border))

        tk.Label(main_content, text='Files', font=(self.__font, 20),
                 bg=self.__colour1, fg=self.__muted, anchor='w').pack(fill='x', padx=20, pady=(0, 12))

        # styling for the table, so it matches the rest of the app
        style = ttk.Style()
        style.theme_use('clam')

        #Makes custom style for table rows
        style.configure('Files.Treeview', background='white', fieldbackground='white',
                        foreground=self.__text, rowheight=36, font=(self.__font, 13), borderwidth=0)
        #styles column headers
        style.configure('Files.Treeview.Heading', background=self.__colour1, foreground=self.__muted,
                        font=(self.__font, 12, 'bold'), relief='flat', padding=(8, 6))

        # The style.map controls dynamic states like when a row is selected or header is hovered over
        style.map('Files.Treeview', background=[('selected', self.__border)],
                  foreground=[('selected', self.__text)])
        style.map('Files.Treeview.Heading', background=[('active', self.__border)])

        # frame that holds the table and its scrollbar
        files_frame = tk.Frame(main_content, bg='white', highlightthickness=1,
                               highlightbackground=self.__border)
        files_frame.pack(fill='both', expand=True, padx=20, pady=(0, 20))

        #defines column IDs and display labels
        #creates the treeview inside files_frame and shows='headings' hides the default empty first tree column
        #selectmode='browse' restricts the user to selecting one row at a time
        columns = ('name', 'date', 'best_xg')
        headings = {'name': 'Name', 'date': 'Date saved', 'best_xg': 'Best xG'}
        files = ttk.Treeview(files_frame, columns=columns, show='headings',
                             style='Files.Treeview', selectmode='browse')

        #configures column alignment and widths
        files.column('name', anchor='w', width=400)
        files.column('date', anchor='w', width=150, stretch=False)
        files.column('best_xg', anchor='w', width=120, stretch=False)

        #Links scrollbar to file explorer.
        # dragging the bar moves the table and scrolling on the table updates the scrollbar's position
        scrollbar = ttk.Scrollbar(files_frame, orient='vertical', command=files.yview)
        files.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        files.pack(side='left', fill='both', expand=True)

        # fills the table, remembering each row's file path so it can be opened
        # adds each record to the bottom of the table and returns unique row id
        # stores file_path in dictionary keyed by row_id so the path stays hidden from the UI
        file_paths = {}
        for simulation_id, name, saved_date, best_xg, file_path in simulations:
            row_id = files.insert('', 'end', values=(name, saved_date, f'{best_xg:.2f}'))
            file_paths[row_id] = file_path

        # sorts the table when a column heading is clicked; clicking again reverses the order
        def sort_by(column, descending):
            # builds list of (cell_value, row_id) tuples for every row in table
            rows = [(files.set(row_id, column), row_id) for row_id in files.get_children()]

            #sorts numerically if by best_xg and case-insensitively for text
            if column == 'best_xg':
                rows.sort(key=lambda row: float(row[0]), reverse=descending)
            else:
                rows.sort(key=lambda row: row[0].lower(), reverse=descending)

            # reorders existing rows using files.move()
            for position, (value, row_id) in enumerate(rows):
                files.move(row_id, '', position)

            # shows an arrow on the sorted column only
            for col in columns:
                files.heading(col, text=headings[col])
            files.heading(column, text=headings[column] + (' ▼' if descending else ' ▲'),
                          command=lambda: sort_by(column, not descending))

        # initialises all the headers and makes name sort ascending first, while date and best_xg sort descending first
        for col in columns:
            files.heading(col, text=headings[col], anchor='w',
                          command=lambda col=col: sort_by(col, col != 'name'))
        files.heading('date', text='Date saved ▼')  # table starts sorted newest first

        # double click or enter opens the selected simulation
        def open_selected(event=None):
            selected = files.selection()
            if selected:
                self.general_loading_screen('Loading selected simulation', lambda: self.results_screen(file_paths[selected[0]]))

        files.bind('<Double-1>', open_selected)
        files.bind('<Return>', open_selected)


    def new_simulation_screen(self):
        # Sets frame for screen and clears all widgets from the screen
        self.clear_container()

        # create heading container
        heading = tk.Frame(self.__container, bg=self.__colour1)
        heading.pack(fill='x', padx=15)

        #making labels for the heading for navigation and help
        icon_label = tk.Label(heading, text='⌂', font=(self.__font, 20), bg=self.__colour1,
                              fg=self.__colour2, width=2, cursor=self.__hand)
        icon_label.pack(side='left', anchor='nw', padx=(8, 10), pady=5)
        icon_label.bind('<Button-1>',
                        lambda event: self.general_loading_screen('Returning to home screen', self.home_screen))
        icon_label.bind('<Enter>', lambda event: icon_label.configure(bg=self.__border))
        icon_label.bind('<Leave>', lambda event: icon_label.configure(bg=self.__colour1))

        # text entry for the simulation name
        name_entry = self.__entry(heading)
        name_entry.pack(side='left', anchor='w', padx=(8,10), pady=8)
        name_entry.insert(0, 'Untitled simulation')
        # auto-selects text when clicked
        name_entry.bind('<FocusIn>', lambda event: name_entry.select_range(0, 'end'))
        help_label = self.__help_button(heading, 'To place players, choose a player type, then click '
                                                 'where you want them on the pitch. To remove a player, click them again.')
        help_label.pack(side='right', anchor='e', padx=(8, 10), pady=8)

        #make another frame below header to store main content of the screen
        # adds two columns, one for the pitch graphic and one for the input panel
        main_content = tk.Frame(self.__container, bg=self.__colour1)
        main_content.pack(fill='x', padx=15)
        main_content.columnconfigure((0,1), weight=1)

        # function to update defender configuration, calls from defender class.
        # runs every single time user clicks the canvas
        # so defender configuration can be updated without user having to choose the option again.
        def update_defenders(chosen_shape=None):
            shape = defender_configuration.get()
            if shape == 'Select option':
                return
            self.__renderer = Defender_Render(self.__pitch, shape)

            # combine general attackers and the shooter if placed into a single list of markable targets
            markable = attacker_pos
            self.__renderer.render(markable)

        # Frame for contextual inputs, so event type, delivery, defense setup, choosing player types
        input_frame = tk.Frame(main_content, bg=self.__colour1)
        input_frame.grid(row=0, column=1, sticky='nsew', padx=15)

        # frame for choosing player types
        # made into a grid to easily iterate and put the different player boxes in
        clicker = tk.Frame(input_frame, bg=self.__colour1)
        clicker.pack(fill='x', padx=15)

        clicker.columnconfigure((0, 1, 2, 3), weight=1, uniform='recent')

        def draw_rings():
            # clears all rings, then redraws them for the current shooter and deliverer
            self.__pitch.clear_rings()
            shooter = single_pos['Shooter']
            deliverer = single_pos['Deliverer']
            if shooter is not None and shooter == deliverer:
                # same attacker has both roles: ring split into yellow and blue sections
                self.__pitch.draw_ring(*shooter, 'Shooter', split_role='Deliverer')
            else:
                if shooter is not None:
                    self.__pitch.draw_ring(*shooter, 'Shooter')
                if deliverer is not None:
                    self.__pitch.draw_ring(*deliverer, 'Deliverer')

        # function that runs every single time the canvas is clicked, creates player ovals
        # checks if positions are all filled and if the clicks are in range
        def on_canvas_click(event):
            # ignore clicks if no role is selected or if the click is above the pitch
            error_label_pitch.config(text='')
            if active_role is None or event.y < margin:
                return

            role = active_role[0]

            # shooter and deliverer are chosen by clicking an attacker that is already placed
            if role == 'Shooter' or role == 'Deliverer':
                for attacker_x, attacker_y in attacker_pos:
                    if abs(event.x - attacker_x) <= 5 and abs(event.y - attacker_y) <= 5:
                        if single_pos[role] == (attacker_x, attacker_y):
                            # clicking the same attacker again removes the role
                            single_pos[role] = None
                        else:
                            single_pos[role] = (attacker_x, attacker_y)
                        draw_rings()
                        update_defenders()
                        return
                # clicked somewhere with no attacker
                error_label_pitch.config(text=f'Click on an attacker to make them the {role.lower()}')
                return

            # clicking on an attacker that is already placed removes it instead of placing a new player
            for attacker_x, attacker_y in attacker_pos:
                if abs(event.x - attacker_x) <= 5 and abs(event.y - attacker_y) <= 5:
                    self.__pitch.clear_player(attacker_x, attacker_y)
                    attacker_pos.remove((attacker_x, attacker_y))
                    # if the deleted attacker was the shooter or deliverer, remove that role too
                    for ring_role in ('Shooter', 'Deliverer'):
                        if single_pos[ring_role] == (attacker_x, attacker_y):
                            single_pos[ring_role] = None
                    draw_rings()
                    update_defenders()
                    return

            # clicking on the goalkeeper removes them
            goalkeeper = single_pos['Goalkeeper']
            if goalkeeper is not None:
                keeper_x, keeper_y = goalkeeper
                if abs(event.x - keeper_x) <= 5 and abs(event.y - keeper_y) <= 5:
                    self.__pitch.clear_player(keeper_x, keeper_y)
                    single_pos['Goalkeeper'] = None
                    update_defenders()
                    return

            role = active_role[0]
            x, y = event.x, event.y

            if role == 'Attacker':
                # maximum 11 attackers
                if len(attacker_pos) > 10:
                    error_label_pitch.config(text='Maximum players reached, cannot add another player')
                    return
                attacker_pos.append((x, y))
            else:
                # if positions with one player (keeper, shooter, deliver) are already placed
                # this replaces it at the new clicked position
                if single_pos[role] is not None:
                    self.__pitch.clear_player(*single_pos[role])
                single_pos[role] = (x, y)

            # draws clicked player and updates defender configuration
            self.__pitch.draw_players(x, y, role)
            update_defenders()

            print(f'{role} placed at: {x}, {y}')

        def reset_pitch():
            # removes every player from the pitch and from the stored positions
            self.__pitch.clear_canvas()
            attacker_pos.clear()
            for role in single_pos:
                single_pos[role] = None
            error_label_pitch.config(text='')

        # canvas creation for player input
        canvas = self.__pitch.create_canvas(main_content)
        canvas.grid(row=0, column=0, sticky='nw', pady=5)
        self.__pitch.draw_pitch()
        margin = self.__pitch.get_margin()
        canvas.bind('<Button-1>', on_canvas_click)

        error_label_pitch = tk.Label(main_content, text='', font=(self.__font, 11), bg=self.__colour1,
                               fg=self.__error, wraplength=300, justify='left', anchor='w')
        error_label_pitch.grid(row=1, column=0, sticky='w', pady=(0, 8))

        reset_button = self.__button(main_content, 'Reset', reset_pitch)
        reset_button.grid(row=2, column=0, sticky='w', pady=(0, 8))

        # role definitions and data structures for tracking placed coordinates
        roles = [('Attacker', 'red'), ('Goalkeeper', 'grey'), ('Shooter', 'yellow'), ('Deliverer', 'blue')]
        attacker_pos = []
        single_pos = {'Goalkeeper': None, 'Shooter': None, 'Deliverer': None}

        # tracks currently selected (role, colour) tuple and references to each role card Frame
        active_role = None
        role_boxes = {}

        # function for toggling role buttons
        def toggle_role(role, colour):
            nonlocal active_role
            if active_role == (role, colour):
                # deselect if clicking the already active role
                active_role = None
                role_boxes[role].configure(bg='white', highlightbackground=self.__border, highlightthickness=1)
                for child in role_boxes[role].winfo_children():
                    child.configure(bg='white')
            else:
                # reset all role cards back to their default unselected appearance
                for r, box in role_boxes.items():
                    box.configure(bg='white', highlightbackground=self.__border, highlightthickness=1)
                    for child in box.winfo_children():
                        child.configure(bg='white')

                # highlight the newly selected role card
                active_role = (role, colour)
                active_box = role_boxes[role]
                active_box.configure(bg=self.__border, highlightbackground=self.__border, highlightthickness=2)
                for child in active_box.winfo_children():
                    child.configure(bg=self.__border)

        # iterates through the role list and creates a label for each position for user selection.
        for column, (role, colour) in enumerate(roles):
            player_box = tk.Frame(clicker, bg='white', width=105, height=105,
                                  highlightthickness=1, highlightbackground=self.__border, cursor=self.__hand)
            player_box.grid(row = 0, column=column, sticky = 'nsew', padx=5, pady=(0,10))
            player_box.pack_propagate(False)
            role_boxes[role] = player_box

            #draws coloured circular icon representing the player role
            player_icon = tk.Canvas(player_box, width=36, height=36, bg='white', highlightthickness=0)
            player_icon.pack(anchor='center', padx=10, pady=(14,4))
            player_icon.create_oval(2,2,34,34, fill=colour, outline=colour)
            # role title label below the icon
            player_text = tk.Label(player_box, text=role, font=(self.__font, 11, 'bold'),
                                   bg='white', fg=self.__text, anchor='center')
            player_text.pack(fill='x', padx=9, pady=(12,2))

            # bind click and hover events across the card frame, icon and label so the whole card is clickable
            for part in (player_box, player_icon, player_text):
                part.bind('<Button-1>', lambda event, r=role, c=colour: toggle_role(r, c))
                part.bind('<Enter>', lambda event, box=player_box, r=role: (box.configure(highlightbackground=self.__colour2)
                          if not active_role or active_role[0] != r else None))
                part.bind('<Leave>', lambda event, box=player_box, r=role: (
                    box.configure(highlightbackground=self.__border)
                    if not active_role or active_role[0] != r else None
                ))

        # dropdown menus for context input
        tk.Label(input_frame, text='Event type', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x', padx=20, pady=(10, 2))
        events = ['Corner', 'Free Kick']
        event_type = self.__dropdown(input_frame, events)
        event_type.pack(fill='x', padx=20, pady=(0, 12))

        tk.Label(input_frame, text='Defender configuration', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x', padx=20, pady=(0, 2))
        d_configs = ['Zonal', 'Man marking', 'Mixed']
        defender_configuration = self.__dropdown(input_frame, d_configs, command= update_defenders)
        defender_configuration.pack(fill='x', padx=20, pady=(0, 12))

        tk.Label(input_frame, text='Delivery type', font=(self.__font, 11, 'bold'), bg=self.__colour1,
                 fg=self.__text, anchor='w').pack(fill='x', padx=20, pady=(0, 2))
        del_types = ['Inswinging', 'Outswinging', 'Straight', 'Through Ball', 'Other/No technique', 'Direct']
        delivery_type = self.__dropdown(input_frame, del_types)
        delivery_type.pack(fill='x', padx=20, pady=(0, 12))

        #used to display validation errors
        error_label = tk.Label(input_frame, text='', font=(self.__font, 11), bg=self.__colour1,
                               fg=self.__error, wraplength=300, justify='left', anchor='w')
        error_label.pack(fill='x', pady=(0, 8))

        # called when pressed calculate xG
        # validates inputs, converts player pixel coordinates to pitch metres
        def attempt_calculate():
            # turns a placed position into a Player object, or None if that player hasn't been placed
            def make_player(position, role):
                if position is None:
                    return None
                return Player(position[0], position[1], role)

            shooter = make_player(single_pos['Shooter'], 'Shooter')
            deliverer = make_player(single_pos['Deliverer'], 'Deliverer')
            goalkeeper = make_player(single_pos['Goalkeeper'], 'Goalkeeper')
            attackers = [Player(x, y, 'Attacker') for x, y in attacker_pos]

            # converts every placed player from canvas pixels into real pitch metres
            for player in [shooter, deliverer, goalkeeper] + attackers:
                if player is not None:
                    player.convert_coordinates(self.__pitch.get_canvas_width(), self.__pitch.get_canvas_height(),
                                               self.__pitch.get_pitch_length(), self.__pitch.get_pitch_width())

            # package inputs into simulation_input, check for direct shots, and validate all constraints
            simulation = Simulation_Input(event_type.get(), delivery_type.get(), defender_configuration.get(),
                                          shooter, deliverer, goalkeeper, attackers)
            simulation.check_direct()
            problem = simulation.validate(self.__pitch.get_pitch_length(), self.__pitch.get_pitch_width())
            if problem:
                error_label.config(text=problem)
                return

            # clears any previous error message, stores simulation and transition to the results screen
            error_label.config(text='')
            self.__simulation = simulation
            self.results_screen(self.__manager.load_simulation(path), path)

        # Primary action button to validate the setup and calculate xG
        calculate_button = self.__button(input_frame, 'Calculate xG', lambda: attempt_calculate())
        calculate_button.pack(fill='x', pady=(0, 14))


    def results_screen(self, results_data, file_path=None):
        # Sets frame for screen and clears all widgets from the screen
        self.clear_container()

        # create heading container
        heading = tk.Frame(self.__container, bg=self.__colour1)
        heading.pack(fill='x', padx=15)

        # making labels for the heading for navigation and help
        icon_label = tk.Label(heading, text='⌂', font=(self.__font, 20), bg=self.__colour1,
                              fg=self.__colour2, width=2, cursor=self.__hand)
        icon_label.pack(side='left', anchor='nw', padx=(8, 10), pady=5)
        icon_label.bind('<Button-1>',
                        lambda event: self.general_loading_screen('Returning to home screen', self.home_screen))
        icon_label.bind('<Enter>', lambda event: icon_label.configure(bg=self.__border))
        icon_label.bind('<Leave>', lambda event: icon_label.configure(bg=self.__colour1))
        name_entry = self.__entry(heading)
        name_entry.pack(side='left', anchor='w', padx=(8, 10), pady=8)
        name_entry.insert(0, results_data['name'])

        main_content = tk.Frame(self.__container, bg=self.__colour1)
        main_content.pack(fill='x', padx=15)
        main_content.columnconfigure((0, 1), weight=1)

        canvas = self.__pitch.create_canvas(main_content)
        canvas.grid(row=0, column=0, sticky='nw', pady=5)
        self.__pitch.draw_pitch()

        display = Results_Display(results_data, self.__pitch, canvas)
        display.draw_shot_path()     # drawn first so the players sit on top of the lines
        display.draw_players()
        best_part, best_xg = display.find_best()

        results_frame = tk.Frame(main_content, bg=self.__colour1)
        results_frame.grid(row=0, column=1, sticky='nw', padx=20, pady=5)

        # xG for each body part, with the best one highlighted
        tk.Label(results_frame, text='xG by body part', font=(self.__font, 20, 'bold'),
                 bg=self.__colour1, fg=self.__colour2).pack(anchor='w', pady=(0, 8))
        for body_part, xg in results_data['xg_results'].items():
            is_best = body_part == best_part
            tk.Label(results_frame, text=f'{body_part}: {xg:.3f}' + ('  ★ best' if is_best else ''),
                     font=(self.__font, 16, 'bold' if is_best else 'normal'),
                     bg=self.__colour1, fg=self.__colour2 if is_best else self.__text).pack(anchor='w')

        # shot details
        details = results_data['shot_details']
        sim = results_data['simulation']
        tk.Label(results_frame,
                 text=f"\n{sim['event_type']}  ·  {sim['delivery_type']}  ·  {sim['defender_shape']}\n"
                      f"Distance to goal: {details['distance']:.1f} m\n"
                      f"Shooting angle: {details['angle']:.1f}°\n"
                      f"Distance to keeper: {details['gk_distance']:.1f} m",
                 font=(self.__font, 14), bg=self.__colour1, fg=self.__text, justify='left').pack(anchor='w')

        # only unsaved results get a save section
        if file_path is None:
            tk.Label(results_frame, text='\nSimulation name', font=(self.__font, 14),
                     bg=self.__colour1, fg=self.__text).pack(anchor='w')
            name_entry = self.__entry(results_frame)
            name_entry.pack(fill='x', pady=(0, 8))
            save_error = tk.Label(results_frame, text='', font=(self.__font, 11),
                                  bg=self.__colour1, fg=self.__error)

            def save():
                name = name_entry.get().strip()
                if not name:
                    save_error.config(text='Enter a name to save')
                    return
                path = self.__manager.save_simulation(results_data, name)
                self.results_screen(results_data, path)    # reopens as a saved simulation

            self.__button(results_frame, 'Save simulation', save).pack(fill='x')
            save_error.pack(anchor='w')




        for body_part, xg in self.__xg_results.items():
            tk.Label(self.__container, text=f'{body_part}: {xg:.3f}', font=(self.__font, 16),
                     bg=self.__colour1, fg=self.__text).pack(anchor='w', padx=30)


    def comparison_screen(self):
        self.clear_container()
        icon_label = tk.Label(self.__container, text='⌂', font=(self.__font, 18), bg=self.__colour1,
                              fg=self.__colour2, width=2)
        icon_label.pack(side='left', anchor='nw', padx=(8, 10), pady=8)
        icon_label.bind('<Button-1>',
                        lambda event: self.general_loading_screen('Returning to home screen', self.home_screen))
        icon_label.bind('<Enter>', lambda event: icon_label.configure(self.__border))
        icon_label.bind('<Leave>', lambda event: icon_label.configure(self.__colour1))
        tk.Label(self.__container, text='Comparison screen', font=(self.__font, 24, 'bold'),
                 bg=self.__colour1, fg=self.__colour2).pack(pady=(0, 4))


    def split_results_screen(self):
        pass

    def general_loading_screen(self, message, next_screen):
        #clears screen so new widgets can be placed
        self.clear_container()

        #Canvas widget used to draw the spinner
        wheel = tk.Canvas(self.__container, width=50, height=50, bg=self.__colour1, highlightthickness=0)
        wheel.pack(expand=True)

        #Draws a 270 degree arc inside the canvas to create the loading wheel graphic
        arc = wheel.create_arc(5, 5, 45, 45, start=0, extent=270, style='arc', outline=self.__colour2, width=5)

        # label to display text to user, message varies as transitions from page to page varies
        message_label = tk.Label(self.__container, text=message, font=(self.__font, 16),
                                 bg=self.__colour1, fg=self.__text, justify='center')
        message_label.pack(expand=True, fill='x', padx=20)

        # wraps the text to the label's current width, so it still fits when the window is resized
        message_label.bind('<Configure>', lambda event: message_label.configure(wraplength=event.width))

        #calls to do the spinning wheel animation
        def spin(angle=0):
            #Checks if the wheel canvas exists before updating to prevent transition errors
            if wheel.winfo_exists():
                #rotates the arc by incrementing starting angle
                wheel.itemconfigure(arc, start=angle)
                #recalls 20 ms later, shifting the angle by 12 degrees counter-clockwise
                self.__root.after(20, spin, angle - 12)

        #calls spin() function
        spin()
        self.__root.after(600, next_screen)

    def special_loading_screen(self):
        pass

    def settings_screen(self):
        self.clear_container()
        icon_label = tk.Label(self.__container, text='⌂', font=(self.__font, 18), bg=self.__colour1,
                              fg=self.__colour2, width=2)
        icon_label.pack(side='left', anchor='nw', padx=(8, 10), pady=8)
        icon_label.bind('<Button-1>',
                        lambda event: self.general_loading_screen('Returning to home screen', self.home_screen))
        icon_label.bind('<Enter>', lambda event: icon_label.configure(self.__border))
        icon_label.bind('<Leave>', lambda event: icon_label.configure(self.__colour1))
        tk.Label(self.__container, text='Settings', font=(self.__font, 24, 'bold'),
                 bg=self.__colour1, fg=self.__colour2).pack(pady=(0, 4))



app = Application()
app.start()
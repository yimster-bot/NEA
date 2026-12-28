import json
import os
import csv
import pickle

from player import Player
from feature_calculation import Feature_Calculation


class Data_Processor:
    def __init__(self, raw_data_path, output_path):
        self.__raw_data_path = raw_data_path
        self.__output_path = output_path
        self.__calculator = Feature_Calculation('scaler.pkl')
        # counts how many shots were removed and why, so it can be reported
        self.__skipped = {'no assisting pass': 0, 'direct kick with head/other': 0, 'no goalkeeper': 0}

    def load_json_files(self):
        # returns the path of every match file; each file is opened one at a time in run()
        # so that all the matches are never held in memory at once
        file_paths = []
        for file_name in sorted(os.listdir(self.__raw_data_path)):
            if file_name.endswith('.json'):
                file_paths.append(os.path.join(self.__raw_data_path, file_name))
        return file_paths

    def filter_set_pieces(self, events):
        # keeps only shots that came from a corner or free kick, excluding penalties
        set_piece_shots = []
        for event in events:
            if event['type']['name'] != 'Shot':
                continue
            if event['play_pattern']['name'] not in ('From Corner', 'From Free Kick'):
                continue
            if event['shot']['type']['name'] == 'Penalty':
                continue
            set_piece_shots.append(event)
        return set_piece_shots

    def to_player(self, location, role):
        # converts a StatsBomb location (120 x 80) into a Player in real pitch metres (105 x 68)
        player = Player(0, 0, role)
        player.set_real_x(location[0] * 105 / 120)
        player.set_real_y(location[1] * 68 / 80)
        return player

    def extract_features(self, shot, events_by_id):
        #creates row in csv with all needed features for one shot event ready for training
        #check for delivery type, if no delivery type then skip row
        delivery_type = self.get_delivery_type(shot, events_by_id)
        if delivery_type is None:
            self.__skipped['no assisting pass'] += 1
            return None

        #checks for body part of shot
        # if the shot is direct and shot by head or other, then skip row because that is a rare scenario
        body_part = shot['shot']['body_part']['name']
        if delivery_type == 'Direct' and body_part in ('Head', 'Other'):
            self.__skipped['direct kick with head/other'] += 1
            return None

        #sets location of goalie, opposing team and team players
        #if there is no goalkeeper then the shot is skipped
        # if there is no freeze frame, the shot is skipped as it would return an empty list
        # which is then skipped for having no goalkeeper
        goalkeeper = None
        attacker_positions = []
        defender_positions = []
        for player in shot['shot'].get('freeze_frame', []):
            if player['teammate']:
                attacker = self.to_player(player['location'], 'Attacker')
                attacker_positions.append((attacker.get_real_x(), attacker.get_real_y()))
            elif player['position']['name'] == 'Goalkeeper':
                goalkeeper = self.to_player(player['location'], 'Goalkeeper')
            else:
                defender = self.to_player(player['location'], 'Defender')
                defender_positions.append((defender.get_real_x(), defender.get_real_y()))

        if goalkeeper is None:
            self.__skipped['no goalkeeper'] += 1
            return None

        shooter = self.to_player(shot['location'], 'Shooter')

        #determines event type
        if shot['play_pattern']['name'] == 'From Corner':
            event_type = 'Corner'
        else:
            event_type = 'Free Kick'

        #determines outcome of shot, goal or no goal
        if shot['shot']['outcome']['name'] == 'Goal':
            goal = 1
        else:
            goal = 0

        #returns a dictionary with column headers as the key and respecting values for the shot
        return {
            'distance': self.__calculator.calculate_distance(shooter),
            'angle': self.__calculator.calculate_angle(shooter),
            'gk_distance': self.__calculator.calculate_gk_distance(shooter, goalkeeper),
            'body_part': body_part,
            'delivery_type': delivery_type,
            'defender_shape': self.cluster_defenders(attacker_positions, defender_positions),
            'event_type': event_type,
            'goal': goal
        }


    def get_delivery_type(self, shot, events_by_id):
        #determines delivery type of the shot
        #if it is a direct free kick, returns direct
        #if the pass event preceding the shot cannot be found, then return None
        #if no pass technique then return 'no technique'
        if shot['shot']['type']['name'] == 'Free Kick':
            return 'Direct'
        key_pass_id = shot['shot'].get('key_pass_id')
        if key_pass_id == None:
            return None
        key_pass = events_by_id[key_pass_id]
        technique = key_pass['pass'].get('technique')
        if technique is None:
            return 'Other/No technique'
        return technique['name']

    def cluster_defenders(self, attacker_positions, defender_positions):
        # classifies the defensive shape by the fraction of defenders standing within 2m of an attacker
        # no defenders or no attackers means nobody is being marked, so it counts as zonal
        if not attacker_positions or not defender_positions:
            return 'Zonal'

        marking = 0
        for defender_x, defender_y in defender_positions:
            for attacker_x, attacker_y in attacker_positions:
                # compares squared distance to 2 squared, so no square root is needed
                if (defender_x-attacker_x)**2 + (defender_y-attacker_y)**2 <= 4:
                    marking += 1
                    # this defender is marking someone, so stop checking other attackers
                    break

        fraction = marking/len(defender_positions)
        if fraction < 0.15:
            return 'Zonal'
        elif fraction < 0.35:
            return 'Mixed'
        else:
            return 'Man marking'


    def normalise_save(self, dataset):
        # scales each continuous feature to between 0 and 1, and saves the min and max values used
        scaler = {}
        for column in ('distance', 'angle', 'gk_distance'):
            values = [row[column] for row in dataset]
            min_val = min(values)
            max_val = max(values)
            scaler[column+'_min'] = min_val
            scaler[column+'_max'] = max_val
            for row in dataset:
                row[column] = (row[column] - min_val)/(max_val - min_val)

        # pickle saves the dictionary to a file so the app can load exactly the same values
        with open('scaler.pkl', 'wb') as file:
            pickle.dump(scaler, file)

        self.save_csv(dataset)

    def save_csv(self, dataset):
        #writes dictionary as rows
        with open(self.__output_path, 'w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=list(dataset[0].keys()))
            #writes column name
            writer.writeheader()
            writer.writerows(dataset)

    def run(self):
        #processes match data and cleans the entries for the CSV
        dataset = []
        #loads each file individually and opens them individually
        file_paths = self.load_json_files()
        for number, file_path in enumerate(file_paths, start=1):
            with open(file_path) as file:
                events = json.load(file)
            # dictionary of every event by its id, so key passes can be found instantly
            events_by_id = {event['id']: event for event in events}
            #adds shot to the dataset if fits requirements
            for shot in self.filter_set_pieces(events):
                row = self.extract_features(shot, events_by_id)
                if row is not None:
                    dataset.append(row)
            if number % 100 ==0:
                print(f'{number} of {len(file_paths)} matches processed')

        print(f'Matches processed: {len(file_paths)}')
        print(f'Set-piece shots kept: {len(dataset)}')
        print(f'Shots skipped: {self.__skipped}')
        print(f'Goals: {sum(row["goal"] for row in dataset)}')
        self.normalise_save(dataset)


processor = Data_Processor('/Users/yim1201/Desktop/Python/open-data/data/events', 'cleaned_data.csv')
processor.run()
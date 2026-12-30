from defenders import Defender_Render

class Results_Display:
    def __init__(self, results_data, pitch, canvas):
        self.__results_data = results_data
        self.__simulation = results_data['simulation']
        self.__pitch = pitch
        self.__canvas = canvas

    def find_best(self):
        # returns the body part with the highest xG and its value
        xg_results = self.__results_data['xg_results']
        best = max(xg_results, key=xg_results.get)
        return best, xg_results[best]

    def draw_player(self):
        # redraws every player where the coach placed them, then the defenders in the chosen shape
        for key in ['shooter', 'deliverer', 'goalkeeper']:
            player = self.__simulation[key]
            self.__pitch.draw_players(player['pixel_x'], player['pixel_y'], player['role'])
        attacker_positions = []
        for attacker in self.__simulation['attackers']:
            self.__pitch.draw_players(attacker['pixel_x'], attacker['pixel_y'], 'Attacker')
            attacker_positions.append((attacker['pixel_x'], attacker['pixel_y']))
        Defender_Render(self.__pitch, self.__simulation['defender_shape']).render(attacker_positions)


    def draw_shot_path(self, deliverer_pos, st_pos):
        # dashed line for the delivery (deliverer to shooter), solid arrow for the shot (shooter to goal centre)
        shooter = self.__simulation['shooter']
        deliverer = self.__simulation['deliverer']
        goal_x, goal_y = self.__pitch.to_pixels(self.__pitch.get_pitch_width() / 2, 0)
        if not self.__simulation['is_direct']:
            self.__canvas.create_line(deliverer['pixel_x'], deliverer['pixel_y'],
                                      shooter['pixel_x'], shooter['pixel_y'],
                                      fill='white', width=2, dash=(6, 4), arrow='last')
        self.__canvas.create_line(shooter['pixel_x'], shooter['pixel_y'], goal_x, goal_y,
                                  fill='yellow', width=2, arrow='last')
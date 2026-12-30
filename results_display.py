class Results_Display:
    def __init__(self, xg_results, best_body_part, canvas):
        self.__xg_results = xg_results
        self.__best_body_part = best_body_part
        self.__canvas = canvas

    def find_best(self):
        best = max(self.__xg_results, key=self.__xg_results.get)
        return best, self.__xg_results[best]

    def display_results(self):
        pass

    def highlight_best(self):
        pass

    def display_shot_details(self, distance, angle, gk_distance, event_type, delivery_type, defender_shape):
        pass

    def draw_shot_path(self, deliverer_pos, st_pos):
        pass
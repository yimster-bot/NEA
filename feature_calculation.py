import math
import numpy as np

class Feature_Calculation:
    def __init__(self, scaler_path):
        self.__scaler_path = scaler_path
        self.__dist_min = None
        self.__dist_max = None
        self.__angle_min = None
        self.__angle_max = None
        self.__gk_min = None
        self.__gk_max = None

    def load_scaler(self):
        pass

    def calculate_distance(self, st_pos):
        #straight line distance between shooter and the center of the goal
        dx=105-st_pos.get_real_x()
        dy=abs(34-st_pos.get_real_y())
        return math.sqrt(dx**2 + dy**2)


    def calculate_angle(self, st_pos):
        #calculates angle of the shooters position using the cosine rule
        # the angle is the angle between the two straight lines going from the shooter to each corner of the goal
        left_post = [30.34, 105]
        right_post =[37.66, 105]
        c = math.sqrt((105-st_pos.get_real_x())**2 + abs(left_post[0]-st_pos.get_real_y())**2)
        b = math.sqrt((105-st_pos.get_real_x())**2 + abs(right_post[0]-st_pos.get_real_y())**2)
        a = 7.32
        if b==0 or c==0:
            return 0
        cos_angle = (b ** 2 + c ** 2 - a ** 2) / (2 * b * c)
        # rounding errors can push the value just outside -1 to 1, where arccos fails
        cos_angle = max(-1, min(1, cos_angle))
        return math.degrees(math.acos(cos_angle))


    def calculate_gk_distance(self, st_pos, gk_pos):
        # straight line distance between shooter and the goalkeeper
        dy=abs(st_pos.get_real_y()-gk_pos.get_real_y())
        dx = abs(st_pos.get_real_x()-gk_pos.get_real_x())
        return math.sqrt(dy**2 + dx**2)


    def normalise(self, value, min_val, max_val):
        pass

    def build_feature_vector(self, norm_distance, norm_gk_distance, norm_angle, delivery_type, defender_shape, event_type, body_part):
        pass
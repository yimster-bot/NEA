import math
import pickle
import numpy as np

class Feature_Calculation:
    def __init__(self, scaler_path):
        # the options for each category, in the order their one-hot columns appear in the feature vector
        self.__delivery_types = ['Inswinging', 'Outswinging', 'Straight', 'Through Ball', 'Other/No technique', 'Direct']
        self.__defender_shapes = ['Zonal', 'Mixed', 'Man marking']
        self.__event_types = ['Corner', 'Free Kick']
        self.__body_parts = ['Right Foot', 'Left Foot', 'Head', 'Other']
        self.__scaler_path = scaler_path
        self.__dist_min = None
        self.__dist_max = None
        self.__angle_min = None
        self.__angle_max = None
        self.__gk_min = None
        self.__gk_max = None

    def load_scaler(self):
        # reads the min and max values saved by Data_Processor.normalise_save()
        with open(self.__scaler_path, 'rb') as file:
            scaler = pickle.load(file)
            self.__dist_min = scaler['distance_min']
            self.__dist_max = scaler['distance_max']
            self.__angle_min = scaler['angle_min']
            self.__angle_max = scaler['angle_max']
            self.__gk_min = scaler['gk_distance_min']
            self.__gk_max = scaler['gk_distance_max']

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
        # min-max normalisation: the minimum becomes 0 and the maximum becomes 1
        return (value-min_val) / (max_val-min_val)

    def normalise_features(self, distance, angle, gk_distance):
        # normalises the three continuous features using the min and max values from the training data
        return (self.normalise(distance, self.__dist_min, self.__dist_max),
                self.normalise(angle, self.__angle_min, self.__angle_max),
                self.normalise(gk_distance, self.__gk_min, self.__gk_max))

    def one_hot(self, value, options):
        # makes the chosen value 1 and all the other options 0 for building feature vectors
        if value not in options:
            raise ValueError(f'Unknown category: {value}')
        return [1 if value == option else 0 for option in options]


    def build_feature_vector(self, norm_distance, norm_angle, norm_gk_distance, delivery_type, defender_shape, event_type, body_part):
        # 18 numbers in a fixed order, used for both training and prediction
        vector = [norm_distance, norm_angle, norm_gk_distance]
        vector += self.one_hot(delivery_type, self.__delivery_types)
        vector += self.one_hot(defender_shape, self.__defender_shapes)
        vector += self.one_hot(event_type, self.__event_types)
        vector += self.one_hot(body_part, self.__body_parts)
        return vector
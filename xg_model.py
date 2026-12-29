import math
import pickle

class xG_Model:
    def __init__(self, model_path):
        self.__model_path = model_path
        self.__weights = None
        self.__bias = None
        self.__is_loaded = False

    def get_is_loaded(self):
        return self.__is_loaded

    def load_model(self):
        # reads the weights and bias saved by Model_Trainer.save_model()
        with open(self.__model_path, 'rb') as file:
            model = pickle.load(file)
        self.__weights = model['weights']
        self.__bias = model['bias']
        self.__is_loaded = True

    def predict(self, feature_vector):
        # returns the xG (a probability between 0 and 1) for one feature vector
        if not self.__is_loaded:
            raise RuntimeError('The model has not been loaded')
        z = sum(weight * value for weight, value in zip(self.__weights, feature_vector)) + self.__bias
        z = max(-500, min(500, z))
        return 1 / (1 + math.exp(-z))
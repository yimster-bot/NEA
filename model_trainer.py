import csv
import math
import pickle
import random
from feature_calculation import Feature_Calculation

class Model_Trainer:
    def __init__(self, dataset_path, model_output_path, k_folds):
        self.__dataset_path = dataset_path
        self.__model_output_path = model_output_path
        self.__k_folds = k_folds
        # how big each step of gradient descent is, and how many times it goes through the data
        self.__learning_rate = 0.01
        self.__epochs = 50
        self.__calculator = Feature_Calculation('scaler.pkl')

    def load_dataset(self):
        X = []
        y = []
        with open(self.__dataset_path) as file:
            for row in csv.DictReader(file):
                vector = self.__calculator.build_feature_vector(float(row['distance']), float(row['angle']), float(row['gk_distance']),
                                                                row['delivery_type'], row['defender_shape'], row['event_type'], row['body_part'])
            X.append(vector)
            y.append(int(row['goal']))

        return X, y

    def sigmoid(self, z):
        z = max(-500, min(z, 500))
        return 1/(1 + math.exp(-z))

    def predict(self, model, vector):
        weights, bias = model
        z = sum(weight * value for weight, value in zip(weights, vector)) + bias
        return self.sigmoid(z)

    def train(self,X_train, y_train):
        weights = [0.0]*len(X_train[0])
        bias = 0.0
        order = list(range(len(X_train)))
        for epoch in range(self.__epochs):
            random.shuffle(order)
            for i in order:
                prediction = self.predict((weights, bias), X_train[i])
                error = prediction - y_train

                for j in range(len(weights)):
                    weights[j] -= self.__learning_rate*error*X_train[i][j]
                bias -= self.__learning_rate*error
        return weights, bias

    def log_loss(self, probabilities, y):
        total = 0
        for p, actual in zip(probabilities, y):
            p = max(1e-15, min(1 - 1e-15, p))
            if actual == 1:
                total += -math.log(p)
            else:
                total += -math.log(1-p)
        return total/len(y)

    def evaluate(self, model, X_val, y_val, goal_rate):
        probabilities = [self.predict(model, vector) for vector in X_val]
        model_loss = self.log_loss(probabilities, y_val)
        baseline_loss = self.log_loss([goal_rate]*len(y_val), y_val)
        correct = sum(1 for p, actual in zip(probabilities, y_val) if (p>=0.5 and actual==1) or (p<=0.5 and actual==0))
        return model_loss, baseline_loss, correct/len(y_val)

    def make_folds(self, y):
        # splits the row numbers into k folds, each with the same share of goals (stratified)
        goal_rows = [i for i in range(len(y)) if y[i] == 1]
        non_goal_rows = [i for i in range(len(y)) if y[i] == 0]
        random.shuffle(goal_rows)
        random.shuffle(non_goal_rows)
        folds = [[] for _ in range(self.__k_folds)]
        for position, row in enumerate(goal_rows):
            folds[position % self.__k_folds].append(row)
        for position, row in enumerate(non_goal_rows):
            folds[position % self.__k_folds].append(row)
        return folds


    def cross_validate(self, X, y):
        folds = self.make_folds(y)
        results = []
        for i in range(self.__k_folds):
            val_rows = folds[i]
            train_rows = []
            for j in range(self.__k_folds):
                if j != 0:
                    for row in folds[j]:
                        train_rows.append(row)
            X_train = [X[row] for row in train_rows]
            y_train = [y[row] for row in train_rows]
            X_val = [X[row] for row in val_rows]
            y_val = [y[row] for row in val_rows]
            model = self.train(X_train, y_train)
            goal_rate = sum(y_train) / len(y_train)
            result = self.evaluate(model, X_val, y_val, goal_rate)
            results.append(result)
            print(f'Fold {i + 1}: log loss {result[0]:.4f}, baseline {result[1]:.4f}, accuracy {result[2]:.2%}')
        return results


    def retrain_full(self, X, y):
        return self.train(X, y)

    def save_model(self, model):
        weights, bias = model
        with open(self.__model_output_path, 'wb') as file:
            pickle.dump({'weights': weights, 'bias': bias}, file)

    def run(self):
        random.seed(42)
        X, y = self.load_dataset()
        print(f'Loaded {len(X)} shots, {sum(y)} goals, {len(X[0])} features')
        results = self.cross_validate(X, y)
        average_loss = sum(result[0] for result in results) / len(results)
        average_baseline = sum(result[1] for result in results) / len(results)
        average_accuracy = sum(result[2] for result in results) / len(results)
        print(f'Average log loss: {average_loss:.4f}, Baseline log loss: {average_baseline:.4f}, '
              f'Average accuracy: {average_accuracy:.2%}')
        if average_loss >= average_baseline:
            print('Warning: the model does not meet success criteria')
        model = self.retrain_full(X, y)
        self.save_model(model)
        print('Model saved')


Model_Trainer('cleaned_data.csv', 'model.pkl', 5).run()
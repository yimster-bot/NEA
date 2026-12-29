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
        # loads dataset from the saved clean csv file and makes the feature vector for training, adding it to a list X
        # adds result to list y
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
        #applies the sigmoid function and returns the probability value
        z = max(-500, min(z, 500))
        return 1/(1 + math.exp(-z))

    def predict(self, model, vector):
        #finds z by dot product with the vector and the weights, add bias and returns sigmoid
        weights, bias = model
        z = sum(weight * value for weight, value in zip(weights, vector)) + bias
        return self.sigmoid(z)

    def train(self,X_train, y_train):
        #trains model, adjusts weights and bias
        weights = [0.0]*len(X_train[0])
        bias = 0.0
        #list of positions of vector values
        order = list(range(len(X_train)))
        # repeats 50 times
        for epoch in range(self.__epochs):
            # shuffles the order of the shot events every epoch so the last shots in the list do not have the final say on the weights
            random.shuffle(order)
            for i in order:
                # predicts the outcome for every shot and calculates error
                prediction = self.predict((weights, bias), X_train[i])
                error = prediction - y_train[i]

                #applies gradient descent for each weight and changes bias
                for j in range(len(weights)):
                    weights[j] -= self.__learning_rate*error*X_train[i][j]
                bias -= self.__learning_rate*error

        #returns model
        return weights, bias

    def log_loss(self, probabilities, y):
        #calculates log loss
        total = 0
        for p, actual in zip(probabilities, y):
            # keeps p just above zero and just below 1, as log(0) is undefined
            p = max(1e-15, min(1 - 1e-15, p))
            if actual == 1:
                total += -math.log(p)
            else:
                total += -math.log(1-p)
        return total/len(y)

    def evaluate(self, model, X_val, y_val, goal_rate):
        #calculates and returns the log loss of the model, baseline and accuracy rate
        probabilities = [self.predict(model, vector) for vector in X_val]
        model_loss = self.log_loss(probabilities, y_val)
        baseline_loss = self.log_loss([goal_rate]*len(y_val), y_val)
        correct = sum(1 for p, actual in zip(probabilities, y_val) if (p>=0.5 and actual==1) or (p<0.5 and actual==0))
        return model_loss, baseline_loss, correct/len(y_val)

    def make_folds(self, y):
        # splits the row numbers into k folds, each with the same share of goals (stratified)
        # separates the goal rows and the non goal rows so each fold has even amount of each
        goal_rows = [i for i in range(len(y)) if y[i] == 1]
        non_goal_rows = [i for i in range(len(y)) if y[i] == 0]
        # shuffle order of rows
        random.shuffle(goal_rows)
        random.shuffle(non_goal_rows)
        # make big list to store each fold
        folds = [[] for _ in range(self.__k_folds)]
        # 'deals' the shots like cards into each fold
        for position, row in enumerate(goal_rows):
            folds[position % self.__k_folds].append(row)
        for position, row in enumerate(non_goal_rows):
            folds[position % self.__k_folds].append(row)
        return folds


    def cross_validate(self, X, y):
        #makes folds and
        folds = self.make_folds(y)
        results = []
        # trains 4 folds and uses one as a test fold, repeats so every fold is the test fold once
        for i in range(self.__k_folds):
            val_rows = folds[i]
            train_rows = []
            for j in range(self.__k_folds):
                if j != i:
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
            # calculates and returns log loss, baseline log loss, and accuracy
            print(f'Fold {i + 1}: log loss {result[0]:.4f}, baseline {result[1]:.4f}, accuracy {result[2]:.2%}')
        return results


    def retrain_full(self, X, y):
        #retrain with full dataset
        return self.train(X, y)

    def save_model(self, model):
        # save weights and bias as dictionary using pickle
        weights, bias = model
        with open(self.__model_output_path, 'wb') as file:
            pickle.dump({'weights': weights, 'bias': bias}, file)

    def run(self):
        #orchestrates all the other methods and actually trains data
        #fixed seed, so the shuffling is the same every run and results can be repeated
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
        #retrains and saves final model
        model = self.retrain_full(X, y)
        self.save_model(model)
        print('Model saved')


if __name__ == '__main__':
    Model_Trainer('cleaned_data.csv', 'model.pkl', 5).run()
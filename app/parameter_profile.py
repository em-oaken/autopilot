import numpy as np


class ParameterProfile:
    def __init__(self, dimension):
        self.dimension = dimension
        self.values = np.random.uniform(low=-1.0, high=1.0, size=self.dimension)

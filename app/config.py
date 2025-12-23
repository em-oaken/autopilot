import numpy as np


class Config:
    def __init__(self, dimension):
        self.dimension = dimension
        self.values = np.random.uniform(low=-1.0, high=1.0, size=self.dimension)

    def mutate(self, mutation_rate=0.2, mutation_strength=2):
        new_profile = Config(self.dimension)
        new_profile.values = np.copy(self.values)
        for i in range(self.dimension):
            if np.random.rand() < mutation_rate:
                # new_profile.values[i] += np.random.uniform(-mutation_strength, mutation_strength)
                new_profile.values[i] += np.random.normal(0, mutation_strength)
        return new_profile
    
    def __repr__(self):
        return f'Config({" ".join(self.values.round(2).astype(str))})'
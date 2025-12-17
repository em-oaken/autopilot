import numpy as np


class ParameterProfile:
    def __init__(self, dimension):
        self.dimension = dimension
        self.values = np.random.uniform(low=-1.0, high=1.0, size=self.dimension)

    def mutate(self, mutation_rate=0.2, mutation_strength=1.5):
        new_profile = ParameterProfile(self.dimension)
        new_profile.values = np.copy(self.values)
        for i in range(self.dimension):
            if np.random.rand() < mutation_rate:
                new_profile.values[i] += np.random.uniform(-mutation_strength, mutation_strength)
                # new_profile.values[i] = np.clip(new_profile.values[i], -1.0, 1.0)
        return new_profile
    
    def __repr__(self):
        return f'Prm({" ".join(self.values.round(2).astype(str))})'
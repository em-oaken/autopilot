from .track import Track
from .object import Object



class Experiment:
    def __init__(self, n_objects=5):
        self.dt = 0.01  # time step in seconds
        self.n_objects = n_objects

        self.track = Track()
        self.objects = [Object(dt=self.dt, track=self.track, id=i) for i in range(self.n_objects)]
    
    def simulate(self):
        for obj in self.objects:
            obj.go()

    def learn(self):
        pass
    



    
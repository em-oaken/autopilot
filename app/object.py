from shapely.geometry import Point
import math

from app.track import Track
from .parameter_profile import ParameterProfile


# Basic vector operations
def vector_length(vector: Point):
    return math.sqrt(vector.x**2 + vector.y**2)

def dot_product(v1: Point, v2: Point):
    return v1.x * v2.x + v1.y * v2.y

def get_angle(v1: Point, v2: Point):
    v1_length, v2_length = vector_length(v1), vector_length(v2)
    if v1_length == 0 or v2_length == 0:
        return 0.0
    dot_product_top = max(-1.0, min(1.0, dot_product(v1, v2)))  # arccos defined on [-1 ... +1]
    angle = math.acos(dot_product_top / (v1_length * v2_length))
    return angle



class Object:
    def __init__(self, dt, track: Track, id: int, mutate_from: Object = None):
        self.dt = dt  # time step in seconds
        self.track = track
        self.id = id

        self.position = self.track.track.interpolate(0)  # starting at beginning of track
        self.position_h = [self.position]
        self.velocity = Point([0.0, 0.0])  # m/s

        self.n_signals = len(self.get_signals())
        if mutate_from is not None:
            self.parameter_profile = mutate_from.mutate()
        else:
            self.parameter_profile = ParameterProfile(dimension=2*self.n_signals)
    
    
    def go(self, stop_distance=2.0):
        # Object will move forward until getting too far away from the track
        while True:
            # if (len(self.position_h) -1) % 50 == 0:
                # print(f"Object {self.id} at position {self.position.x:.2f}, {self.position.y:.2f}, distance to track {self.track.track.distance(self.position):.2f}")
            acc_x, acc_y = self.compute_acceleration()

            self.position = Point([self.position.x + self.velocity.x*self.dt,
                                   self.position.y + self.velocity.y*self.dt])
            self.position_h.append(self.position)
            
            
            self.velocity = Point([self.velocity.x + acc_x*self.dt,
                                   self.velocity.y + acc_y*self.dt])

            if self.track.track.distance(self.position) > stop_distance:
                break
        # print(f'Object {self.id} stopped at position ({self.position.x:.2f}, {self.position.y:.2f})'
        #       f' after {len(self.position_h)} steps. Score: {self.get_score():.2f}')
    

    def compute_acceleration(self):
        signals = self.get_signals()
        acc_x = sum([signal * prm for signal in signals for prm in self.parameter_profile.values[:self.n_signals]])
        acc_y = sum([signal * prm for signal in signals for prm in self.parameter_profile.values[self.n_signals:]])
        return acc_x, acc_y


    def get_signals(self):

        # 1. Start signal
        start_signal = 1.0 if len(self.position_h) == 1 else 0.0

        # 2. Distance to track
        distance_to_track = self.track.track.distance(self.position)
        
        # 3. Angle of velocity vector compared to track direction
        closest_point = self.track.track.interpolate(self.track.track.project(self.position))
        track_direction = self.track.get_track_direction_vector(closest_point)
        velocity_angle_to_track = get_angle(self.velocity, track_direction)
        
        return [start_signal, distance_to_track, velocity_angle_to_track]
    

    




    
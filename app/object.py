from shapely.geometry import Point
import math

from app.track import Track
from .parameter_profile import ParameterProfile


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
        epsilon = 0.01  # small distance for numerical differentiation
        next_point = self.track.track.interpolate(
            min(self.track.track.project(self.position) + epsilon, self.track.track.length)
        )
        
        # Track direction vector
        track_dx, track_dy = next_point.x - closest_point.x, next_point.y - closest_point.y
        track_length = math.sqrt(track_dx**2 + track_dy**2)
        
        if track_length > 0:
            track_dx /= track_length
            track_dy /= track_length
        else:
            track_dx, track_dy = 0.0, 0.0  # default direction if no movement
        
        # Velocity vector
        vel_length = math.sqrt(self.velocity.x**2 + self.velocity.y**2)
        if vel_length > 0:
            vel_dx, vel_dy = self.velocity.x / vel_length, self.velocity.y / vel_length
            dot_product = vel_dx * track_dx + vel_dy * track_dy  # Angle between velocity and track direction using dot product
            dot_product = max(-1.0, min(1.0, dot_product))  # Clamp to avoid numerical issues
            velocity_angle_to_track = math.acos(dot_product)
        else:
            velocity_angle_to_track = 0.0  # no velocity, no angle
        
        return [start_signal, distance_to_track, velocity_angle_to_track]


    def get_score(self):
        # Score could be based on how far along the track the object got
        score = (
            self.track.track.project(self.position)/self.track.track.length
            - self.track.track.interpolate(self.track.track.length).distance(self.position)
            - len(self.position_h) * 0.01  # penalize for time taken
        )
        return score
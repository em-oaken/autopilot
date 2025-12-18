from shapely.geometry import Point, LineString

import math


class Track:
    def __init__(self, name='default'):
        self.name = name

        match self.name:
            case _:
                self.track = LineString([(0,0), (100,0)])
    
    def get_track_direction_vector(self, position_on_track):
        epsilon = 0.01  # small distance for numerical differentiation
        next_point = self.track.interpolate(
            min(self.track.project(position_on_track) + epsilon, self.track.length)
        )
        
        # Track direction vector
        track_dx, track_dy = next_point.x - position_on_track.x, next_point.y - position_on_track.y
        track_length = math.sqrt(track_dx**2 + track_dy**2)
        
        if track_length > 0:
            track_dx /= track_length
            track_dy /= track_length
        else:
            track_dx, track_dy = 0.0, 0.0  # default direction if no movement
        return Point(track_dx, track_dy)
    
    
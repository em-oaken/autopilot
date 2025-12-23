from shapely.geometry import Point, LineString

import math


class Track:
    def __init__(self, name='default'):
        self.name = name

        match self.name:
            case 'left turn':
                self.track = LineString([(0,0), (50,0), (50,50)])
            case 'left then right turn':
                self.track = LineString([(0,0), (50,0), (50,50), (100,50)])
            case 'right turn':
                self.track = LineString([(0,0), (50,0), (50,-50)])
            case _:
                self.track = LineString([(0,0), (100,0)])
        
        self.length = self.track.length
    
    def get_track_direction_vector(self, position_on_track: float):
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
    
    def get_reference_frame_vector(self, vector='x'):
        if vector == 'x':
            return Point([1.0, 0.0])
        elif vector == 'y':
            return Point([0.0, 1.0])
    
    
    
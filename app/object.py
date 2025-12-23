from shapely.geometry import Point, LineString
import pandas as pd
import math

from app.track import Track
from .config import Config


# Basic vector operations
def vector_length(vector: Point):
    return math.sqrt(vector.x**2 + vector.y**2)

def distance_between_points(p1: Point, p2: Point):
    return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2)

def dot_product(v1: Point, v2: Point):
    return v1.x * v2.x + v1.y * v2.y

def get_angle(v1: Point, v2: Point):
    v1_length, v2_length = vector_length(v1), vector_length(v2)
    if v1_length == 0 or v2_length == 0:
        return 0.0
    cos_angle = dot_product(v1, v2)/(v1_length*v2_length)
    return math.acos(cos_angle)

def pseudoinfinite_line(original_line: LineString, extension_factor=1e6) -> LineString:
    # Extend a line segment to a pseudoinfinite line for intersection calculations
    line_length = original_line.length
    if line_length == 0:
        return original_line

    start_point = original_line.interpolate(0)
    end_point = original_line.interpolate(line_length)

    direction_vector = Point([
        (end_point.x - start_point.x) / line_length,
        (end_point.y - start_point.y) / line_length
    ])

    new_start = Point([
        start_point.x - direction_vector.x * extension_factor,
        start_point.y - direction_vector.y * extension_factor
    ])
    new_end = Point([
        end_point.x + direction_vector.x * extension_factor,
        end_point.y + direction_vector.y * extension_factor
    ])

    return LineString([new_start, new_end])



class Object:
    def __init__(self, dt, track: Track, id: int, mutate_from: Object = None):
        self.dt = dt  # time step in seconds
        self.track = track
        self.stop_distance = self.track.length * 0.5
        self.id = id
        self.parent_id = None

        self.position = self.track.track.interpolate(0)  # starting at beginning of track
        self.position_h = [self.position]
        self.velocity = Point([0.0, 0.0])  # m/s in reference frame

        self.signals_h = []
        self.n_signals = len(self.get_signals())
        self.acc_local_frame_h = []
        self.acc_ref_frame_h = []

        if mutate_from is not None:
            self.parent_id = mutate_from.id
            self.config = mutate_from.config.mutate()
        else:
            self.config = Config(dimension=2*self.n_signals)
    
    
    def go(self):
        # Object will move forward until getting too far away from the track
        while True:
            acc_in_object_frame = self.compute_acceleration()
            self.acc_local_frame_h.append(acc_in_object_frame)
            acc_in_ref_frame = self.to_reference_frame(acc_in_object_frame)
            self.acc_ref_frame_h.append(acc_in_ref_frame)

            self.position = Point([self.position.x + self.velocity.x*self.dt,
                                   self.position.y + self.velocity.y*self.dt])
            self.position_h.append(self.position)

            # object_angle_in_referenceframe = get_angle(self.velocity, self.track.get_reference_frame_vector('x'))
            # print(f'Speed vector: {self.velocity}, angle in ref frame: {object_angle_in_referenceframe:.2f} rad', end='')
            # print('')
            
            self.velocity = Point([self.velocity.x + acc_in_ref_frame.x*self.dt,
                                   self.velocity.y + acc_in_ref_frame.y*self.dt])

            if self.track.track.distance(self.position) > self.stop_distance:
                # For introspection
                # fname = f'object_{self.id}_{self.config}'
                # locframe_acc = pd.DataFrame([(a.x, a.y) for a in self.acc_local_frame_h], columns=['LOCaccx', 'LOCaccy'])
                # refframe_acc = pd.DataFrame([(a.x, a.y) for a in self.acc_ref_frame_h], columns=['REFaccx', 'REFaccy'])
                # pos = pd.DataFrame([(pt.x, pt.y) for pt in self.position_h], columns=['posx', 'posy'])
                # signals = pd.DataFrame([(a,b,c) for a,b,c in self.signals_h], columns=['start_signal', 'distance_to_track', 'velocity_angle_to_track'])
                # pd.concat([locframe_acc, refframe_acc, pos, signals], axis=1).to_excel(f'{fname}.xlsx')

                break
        
    

    def compute_acceleration(self):
        signals = self.get_signals()
        acc_x = sum([signal * prm for signal in signals for prm in self.config.values[:self.n_signals]])
        acc_y = sum([signal * prm for signal in signals for prm in self.config.values[self.n_signals:]])
        return Point(acc_x, acc_y)
    

    def to_reference_frame(self, vector: Point):
        # Direction of speed vector defines angle of object in reference frame
        object_angle_in_referenceframe = get_angle(self.velocity, self.track.get_reference_frame_vector('x'))

        return Point([
            vector.x * math.cos(object_angle_in_referenceframe) - vector.y * math.sin(object_angle_in_referenceframe),
            vector.x * math.sin(object_angle_in_referenceframe) + vector.y * math.cos(object_angle_in_referenceframe)
        ])


    def get_signals(self):

        # 1. Start signal
        start_signal = 1.0 if len(self.position_h) <= 1 else 0.0

        # 2. Distance to track
        distance_to_track = self.track.track.distance(self.position)

        # Speed vector and its squared magnitude
        velocity_magnitude = vector_length(self.velocity)
        velocity_magnitude_squared = velocity_magnitude ** 2
        
        # 3. Angle of velocity vector compared to track direction
        closest_point = self.track.track.interpolate(self.track.track.project(self.position))
        track_direction = self.track.get_track_direction_vector(closest_point)
        velocity_angle_to_track = get_angle(self.velocity, track_direction)

        # 4. Track on left or right
        orthogonal_vector = Point([-self.velocity.y, self.velocity.x])  # 90 degree rotation
        orthogonal_vector_extended = pseudoinfinite_line(LineString([
                self.position,
                Point([self.position.x-self.velocity.y, self.position.y+self.velocity.x])  # 90 degree rotation
        ]))
        intersection_with_track = orthogonal_vector_extended.intersection(pseudoinfinite_line(self.track.track))  # TODO: Should extend only the fragment around the object
        if intersection_with_track.geom_type == 'Point':
            distance_to_infinitetrack = distance_between_points(self.position, intersection_with_track)
            if distance_to_infinitetrack > 0:
                # Determine which side the track is on
                to_track_vector = Point([
                    intersection_with_track.x - self.position.x,
                    intersection_with_track.y - self.position.y
                ])
                cross_product = orthogonal_vector.x * to_track_vector.x - orthogonal_vector.y * to_track_vector.y
                left_or_right = 1.0 if cross_product > 0 else -1.0
        else:
            distance_to_infinitetrack = 0
            left_or_right = 0

        
        # Compile
        refreshed_signals = [start_signal, distance_to_track, velocity_magnitude, velocity_magnitude_squared, velocity_angle_to_track, distance_to_infinitetrack, left_or_right]
        self.signals_h.append(refreshed_signals)
        
        return refreshed_signals
    

    
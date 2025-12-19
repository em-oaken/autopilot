import math
import numpy as np
from shapely.geometry import Point

from app.object import vector_length, dot_product, get_angle, Object
from app.track import Track


def test_vector_length():
    assert math.isclose(vector_length(Point(7, 0)), 7.0, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(vector_length(Point(0, -6)), 6.0, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(vector_length(Point(3, 4)), 5.0, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(vector_length(Point(0, 0)), 0.0, rel_tol=0, abs_tol=1e-12)


def test_dot_product():
    assert dot_product(Point(1, 2), Point(-2, 3)) == (1 * -2 + 2 * 3)


def test_get_angle():
    # Same direction -> 0
    a = Point(1, 0)
    b = Point(2, 0)
    assert math.isclose(get_angle(a, b), 0.0, rel_tol=0, abs_tol=1e-12)

    # Orthogonal -> pi/2
    c = Point(0, 1)
    angle = get_angle(a, c)
    assert math.isclose(angle, math.pi / 2.0, rel_tol=0, abs_tol=1e-12)

    # Orthogonal -> pi/2. Test that vector length doesn't matter
    d = Point(0, 10)
    angle = get_angle(b, d)
    assert math.isclose(angle, math.pi / 2.0, rel_tol=0, abs_tol=1e-12)

    # Any zero vector returns 0.0 by design
    z = Point(0, 0)
    assert math.isclose(get_angle(a, z), 0.0, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(get_angle(z, c), 0.0, rel_tol=0, abs_tol=1e-12)



def test_object_init_defaults_and_signals_initial():
    t = Track()
    obj = Object(dt=0.1, track=t, id=1)

    # Initial position at start of track (0,0) and zero velocity
    assert math.isclose(obj.position.x, 0.0, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(obj.position.y, 0.0, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(obj.velocity.x, 0.0, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(obj.velocity.y, 0.0, rel_tol=0, abs_tol=1e-12)

    # Signals: [start_signal, distance_to_track, velocity_angle_to_track]
    sig = obj.get_signals()
    assert len(sig) >= 1
    assert math.isclose(sig[0], 1.0, rel_tol=0, abs_tol=1e-12)  # start flag on first step
    assert math.isclose(sig[1], 0.0, rel_tol=0, abs_tol=1e-12)  # distance from track = 0
    assert math.isclose(sig[2], 0.0, rel_tol=0, abs_tol=1e-12)  # zero-velocity angle treated as 0

    # Parameter profile sized to 2 * n_signals
    assert obj.n_signals == len(sig)
    assert obj.parameter_profile.dimension == 2 * obj.n_signals


def test_compute_acceleration_matches_implemented_formula():
    # Make acceleration deterministic by overriding signals and params
    t = Track()
    obj = Object(dt=0.1, track=t, id=2)
    obj.get_signals = lambda: [1.0, 2.0, 3.0]

    # Set parameter values
    obj.parameter_profile.values = np.array([
        0.1, 0.2, 0.3,
        -1.0, 0.0, 2.0
    ])

    ax_expected = sum([s*prm for s in obj.get_signals() for prm in obj.parameter_profile.values[:obj.n_signals]])
    ay_expected = sum([s*prm for s in obj.get_signals() for prm in obj.parameter_profile.values[obj.n_signals:]])

    ax, ay = obj.compute_acceleration()
    assert math.isclose(ax, ax_expected, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(ay, ay_expected, rel_tol=0, abs_tol=1e-12)


def test_go_moves_off_track_and_stops():
    # Configure deterministic upward acceleration so the object leaves the track quickly
    t = Track()
    obj = Object(dt=0.1, track=t, id=3)
    obj.get_signals = lambda: [1.0, 2.0, 3.0]

    # Object will move along the Y axis away from the track
    obj.parameter_profile.values = np.array([
        0.0, 0.0, 0.0,
        1.0, 0.0, 0.0
    ])

    stop_distance = 0.5
    obj.go(stop_distance=stop_distance)

    # Should have taken at least one movement step and then stopped
    assert len(obj.position_h) >= 3  # initial + at least two iterations

    # Final distance strictly greater than stop_distance per break condition
    final_distance = t.track.distance(obj.position)
    assert final_distance >= stop_distance

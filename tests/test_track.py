import math
from shapely.geometry import Point, LineString

from app.track import Track


def test_track_initializes_with_default_line():
    t = Track()
    assert t.name == 'default'
    assert isinstance(t.track, LineString)

    # Check endpoints
    coords = list(t.track.coords)
    assert coords[0] == (0.0, 0.0) and coords[1] == (100.0, 0.0)

    # Length should be exactly 100 on the x-axis
    assert math.isclose(t.track.length, 100.0, rel_tol=0, abs_tol=1e-9)


def test_track_distance_from_offline_point():
    t = Track()
    p = Point(0, 10)

    # Perpendicular distance from (0,10) to the x-axis segment [0,100] is 10
    assert math.isclose(t.track.distance(p), 10.0, rel_tol=0, abs_tol=1e-9)


def test_track_interpolation_and_projection():
    t = Track()

    # Interpolate 25 units along the track -> (25, 0)
    p25 = t.track.interpolate(25.0)
    assert p25.x == 25.0 and p25.y == 0.0

    # Project a point near (30, 5) onto the track -> distance ~30, point (30, 0)
    q = Point(30.0, 5.0)
    d_along = t.track.project(q)
    assert math.isclose(d_along, 30.0, rel_tol=0, abs_tol=1e-9)

    proj_point = t.track.interpolate(d_along)
    assert proj_point.x == 30.0 and proj_point.y == 0.0

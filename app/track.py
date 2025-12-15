from shapely.geometry import LineString


class Track:
    def __init__(self, name='default'):
        self.name = name

        match self.name:
            case _:
                self.track = LineString([(0,0), (100,0)])
    
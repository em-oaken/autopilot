import os
import math
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from app.experiment import Experiment
from app.parameter_profile import ParameterProfile
from app.object import Object


def test_setup_nextgen_first_generation_creates_objects():
    exp = Experiment(n_objects=4)
    assert exp.generation == 0

    exp.setup_nextgen()

    assert exp.generation == 1
    assert hasattr(exp, 'objects')
    assert len(exp.objects) == 4

    # Objects are instances of Object with sequential IDs
    ids = [o.id for o in exp.objects]
    assert len(set(ids)) == 4
    assert all(isinstance(o, Object) for o in exp.objects)

    # Sanity on properties
    assert exp.objects[0].dt == exp.dt
    assert exp.objects[0].track is exp.track


def test_learn_builds_dataframe_with_expected_columns():
    exp = Experiment(n_objects=2)
    exp.setup_nextgen()

    # Avoid long simulate: set simple positions and histories
    for idx, obj in enumerate(exp.objects):
        obj.position = Point(10.0 * (idx + 1), 0.0)
        obj.position_h = [obj.position] * (idx + 2)  # varying time penalty
    exp.learn()

    assert isinstance(exp.all_objects_created, pd.DataFrame)
    assert set(exp.all_objects_created['gen'].tolist()) == {1}
    assert exp.all_objects_created['score'].apply(np.isfinite).all()


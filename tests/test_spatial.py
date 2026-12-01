from facility.ecs import SpatialGrid


def test_radius_is_exact_and_crosses_cells():
    g = SpatialGrid(cell=4.0)
    g.insert(1, 3.9, 3.9)
    g.insert(2, 4.1, 4.1)          # neighbouring cell
    g.insert(3, 3.9 + 1.01, 3.9)
    assert g.in_radius(3.9, 3.9, 1.0) == [1, 2]


def test_move_and_remove_update_membership():
    g = SpatialGrid(cell=4.0)
    g.insert(7, 1.0, 1.0)
    g.move(7, 21.0, 1.0)
    assert g.in_radius(1.0, 1.0, 2.0) == []
    assert g.in_rect(20, 0, 24, 4) == [7]
    g.remove(7)
    assert g.in_rect(0, 0, 100, 100) == [] and 7 not in g


def test_rect_is_half_open_and_handles_negative_coordinates():
    g = SpatialGrid(cell=4.0)
    g.insert(1, -0.5, -0.5)
    g.insert(2, 8.0, 0.0)
    assert g.in_rect(-32, -32, 8, 8) == [1]

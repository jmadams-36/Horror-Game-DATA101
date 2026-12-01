from facility.world.pathfinding import find_path

OPEN = {(x, 0) for x in range(6)} | {(5, y) for y in range(4)}


def passable(x, y):
    return (x, y) in OPEN


def test_path_basics():
    path = find_path((0, 0), (5, 3), passable)
    assert path[0] == (0, 0) and path[-1] == (5, 3) and len(path) == 9
    assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(path, path[1:]))
    assert find_path((0, 0), (9, 9), passable) is None
    assert find_path((0, 0), (0, 0), passable) == [(0, 0)]

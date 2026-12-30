"""The street nets of seeds 1 to 100, shared by every location, and how a block turns to fit one. Plain Python, no Blender."""
import json
import os

_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stages', 'vigan', 'stage.json')
_data = None


def stage(seed):
    global _data
    _data = _data or json.load(open(_FILE))['stages']
    return _data[seed]


def turned(have, need):
    """Quarter turns clockwise with the fewest openings to close, by the first letters of the sides: r, p or w."""
    best = None
    for q in range(4):
        pairs = [(have[(k - q) % 4], need[k]) for k in range(4)]
        if all(h == n or h + n in ('pw', 'rw', 'rp') for h, n in pairs):
            shut = sum(h != n for h, n in pairs)
            if best is None or shut < best[1]:
                best = (q, shut)
    return best[0]

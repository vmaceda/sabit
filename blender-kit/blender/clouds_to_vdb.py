"""Turns the cloud field saved by generate_sky.py --grid into a volume Blender opens. Needs numpy and pyopenvdb (apt: python3-openvdb).

    python generate_sky.py intramuros late_gold --grid late_gold.npz
    python3 clouds_to_vdb.py late_gold.npz ../stages/intramuros/sky/late_gold_clouds.vdb
"""
import os
import sys

import numpy as np
import pyopenvdb as vdb

src, dst = sys.argv[1:3]
z = np.load(src)
d, dx, base = z['d'].astype(np.float32).transpose(2, 1, 0), float(z['dx']), float(z['base'])      # x, y, z
d = np.ascontiguousarray(np.round(d * 24) / 24)                    # openvdb reads plain memory order
g = vdb.FloatGrid()
g.name, g.gridClass, g.saveFloatAsHalf = 'density', vdb.GridClass.FOG_VOLUME, True
g.copyFromArray(d, tolerance=0.0)
h = d.shape[0] * dx / 2
g.transform = vdb.createLinearTransform([[dx, 0, 0, 0], [0, dx, 0, 0], [0, 0, dx, 0], [dx / 2 - h, dx / 2 - h, base + dx / 2, 1]])
g.prune()
vdb.write(dst, [g])
print(dst, round(os.path.getsize(dst) / 1e6, 1), 'MB')

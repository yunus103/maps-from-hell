"""Shared core of the P_ kit: the city's houses and street things in the pilot street's look (tools/map/pilot).

A module is a function f(g, wall) that draws into a core.G with the pilot's parts. x runs 0..w along the frontage, y goes
into the building, z is up; origin = left end of the frontage on the building line at the ground datum, the same socket as
the K_ kit. Ground floor 0..GF (skirt down to SKIRT for sloping plots), upper storeys FH each.

`wall` is the paint the city gives each building (Placement.c): use it, mix() it or scale it like any colour. Every module
is built twice with different paints, and what changes is stored per vertex as the share of wall paint. So a shape costs its
bytes once, whatever number of colours stand in the city.
"""
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / 'pilot'), str(HERE.parent)]
sys.modules.setdefault('bpy', types.ModuleType('bpy'))  # props.py only needs it for its sculpted cats

GF, FH, SKIRT, DEPTH = 3.6, 3.2, -1.5, 10.0
WIDTHS, FLOORS = (4, 6, 8), (2, 3, 4)
MODULES = {}  # name: (function, options)


def module(name, kind, far=True, **o):
    """kind: up | ground | roof | body | lod | prop, what stands around it in the light bake (bake.py CONTEXT).
    far: also build it with g.detail = 0, the version drawn past ~60 m; the game finds it by itself (name + '~').
    thin=False: bars and wires never dissolve with distance."""
    def add(f):
        assert name.startswith('P_') and name not in MODULES, name
        MODULES[name] = f, dict(kind=kind, far=far, **o)
        return f
    return add

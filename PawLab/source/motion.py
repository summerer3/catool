"""Contact geometry shared by the mechanism tests and Blender animation."""
import math

import numpy as np

CENTRES = [(-96, -76), (96, -76), (96, 76), (-96, 76)]
RADII = [22.5, 15.5, 15.5, 15.5]


def belt_path(points=CENTRES):
    track = []
    angles = []
    count = len(points)
    for i, p in enumerate(points):
        j = (i+1) % count
        dx, dy = np.subtract(points[j], p)
        angles.append(math.atan2(dy, dx)-math.acos((RADII[i]-RADII[j])/math.hypot(dx, dy)))
    for i, (x, y) in enumerate(points):
        a = angles[i-1]
        for t in np.linspace(a, a+(angles[i]-a) % (2*math.pi), 22):
            track.append((x+RADII[i]*math.cos(t), y+RADII[i]*math.sin(t), 55))
    return track+[track[0]]


def lift(degrees):
    angle = (np.asarray(degrees)+180) % 360-180
    return .5+.5*np.cos(np.pi*np.clip(angle/27, -1, 1))


def travel(phase, vertical):
    # Support function of the cam under a round-ended translating follower.
    phi = np.asarray(phase)[..., None]
    u = np.linspace(-7.4, 7.4, 149)
    c = lift(phi+u)
    if vertical:
        x, y, radius = 12*c, 58*np.sin(np.radians(u)), 3.6
    else:
        rho = 31+13*c
        x, y, radius = rho*np.cos(np.radians(u))-31, rho*np.sin(np.radians(u)), 3.95
    rem = radius**2-y*y
    return np.max(np.where(rem >= 0, x+np.sqrt(np.maximum(0, rem))-radius, -100), axis=-1)

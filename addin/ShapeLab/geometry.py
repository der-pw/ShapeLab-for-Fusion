"""Pure geometry: all lengths in mm, angles in degrees at the public interface."""
from dataclasses import dataclass, asdict, fields
from math import sin, cos, pi, hypot, sqrt, radians, atan2
from random import Random
from functools import lru_cache

TAU = 2*pi
FAMILIES = ('Wave', 'Squircle', 'Pebble', 'Twisted Star')

@dataclass
class Settings:
    family: str = 'Wave'
    mode: str = 'Precision'
    sizing: str = 'XY'
    width: float = 118.0
    height: float = 106.0
    radius: float = 60.0
    rotation: float = 0.0
    n: int = 5
    diagonal_ne: float = 0.0
    diagonal_nw: float = 0.0
    units: str = 'relative'
    relative: float = 20.0
    absolute: float = 6.0
    exponent: float = 4.0
    corner_style: str = 'Superellipse'
    corner_relative: float = 40.0
    corner_absolute: float = 12.0
    complexity: int = 4
    seed: int = 42
    sharpness: float = 2.0
    twist: float = 0.45
    segments: int = 8
    quality: int = 32
    plane: str = 'XY'

    @classmethod
    def from_dict(cls, data):
        values={f.name: data[f.name] for f in fields(cls) if f.name in data}
        if values.get('corner_style')=='Kreisradius': values['corner_style']='Circular Radius'
        return cls(**values)

    def to_dict(self):
        return asdict(self)

def bounds(points):
    x, y = zip(*points)
    return min(x), min(y), max(x), max(y)

def rot(p, a):
    x,y=p
    return (x*cos(a)-y*sin(a), x*sin(a)+y*cos(a))

@lru_cache(maxsize=256)
def pebble_coeff(seed, complexity):
    rng=Random(seed)
    return tuple((rng.uniform(.5,1.0)/(k**1.25), rng.uniform(0, TAU))
                 for k in range(2,complexity+2))

def pebble_signal(t, cfg):
    return sum(a*cos(k*t+p) for k,(a,p) in enumerate(pebble_coeff(cfg.seed,cfg.complexity),2))

@lru_cache(maxsize=256)
def pebble_limits(seed, complexity):
    cfg=Settings(seed=seed,complexity=complexity)
    v=[pebble_signal(TAU*i/2048,cfg) for i in range(2048)]
    return min(v), max(v)

def unit_point(t, cfg, depth):
    if cfg.family == 'Squircle':
        # Polar representation of the superellipse, uniform polar angle.
        c,s=cos(t),sin(t)
        r=(abs(c)**cfg.exponent+abs(s)**cfg.exponent)**(-1/cfg.exponent)
        return r*c,r*s
    if cfg.family == 'Wave':
        w=(1+cos(cfg.n*t))/2
    elif cfg.family == 'Twisted Star':
        p=cfg.n*t
        w=((1+cos(p+cfg.twist*(1-cos(p))))/2)**cfg.sharpness
    elif cfg.family == 'Pebble':
        low,high=pebble_limits(cfg.seed,cfg.complexity)
        w=max(0,min(1,(pebble_signal(t,cfg)-low)/(high-low)))
    else:
        raise ValueError('Unknown shape.')
    r=1-depth*(1-w)
    if cfg.family == 'Wave':
        # A smooth, one-sided radial stretch. The opposite half is unchanged.
        # Apply before rotation and sizing so XY remains the outer-size target.
        for value,angle in ((cfg.diagonal_ne,pi/4),(cfg.diagonal_nw,3*pi/4)):
            if value:
                direction=angle if value>0 else angle+pi
                r*=1+abs(value)/100*max(0.,cos(t-direction))**4
    return r*cos(t),r*sin(t)

def validate(c):
    if c.family not in FAMILIES or c.mode not in ('Precision','Sculpt'):
        raise ValueError('Unknown mode or shape.')
    if c.sizing not in ('XY','Radius') or c.units not in ('relative','absolute'):
        raise ValueError('Unknown sizing option.')
    if not (0.5<=c.width<=5000 and 0.5<=c.height<=5000 and .25<=c.radius<=2500):
        raise ValueError('Outer dimensions: 0.5–5000 mm; circumradius: 0.25–2500 mm.')
    if not (3<=c.n<=16 and 2<=c.exponent<=12 and 2<=c.complexity<=8 and
            -100<=c.diagonal_ne<=100 and -100<=c.diagonal_nw<=100 and
            0<=c.relative<=80 and 0<=c.absolute<=5000 and
            0<=c.corner_relative<=100 and 0<=c.corner_absolute<=2500 and
            1<=c.sharpness<=4 and -.8<=c.twist<=.8 and
            4<=c.segments<=16 and 16<=c.quality<=48):
        raise ValueError('Shape parameter is outside the allowed range.')

def scale_data(c, depth):
    return _scale_cached(tuple(c.to_dict().items()),depth)

@lru_cache(maxsize=256)
def _scale_cached(key, depth):
    c=Settings.from_dict(dict(key))
    a=radians(c.rotation)
    raw=[rot(unit_point(TAU*i/4096,c,depth),a) for i in range(4096)]
    if c.sizing=='Radius':
        s=c.radius/max(hypot(x,y) for x,y in raw)
        return s,s,0.,0.
    x0,y0,x1,y1=bounds(raw)
    return c.width/(x1-x0),c.height/(y1-y0),(x0+x1)/2,(y0+y1)/2

def depth_mm(c, ratio):
    sx,sy,_,_=scale_data(c,ratio)
    return min(sx,sy)*ratio

def actual_depth(c):
    if c.units=='relative':
        return c.relative/100
    target=c.absolute
    if target>depth_mm(c,.8)+1e-8:
        raise ValueError('Absolute depth is too large for these dimensions (maximum 80%).')
    lo,hi=0.,.8
    for _ in range(24):
        mid=(lo+hi)/2
        if depth_mm(c,mid)<target: lo=mid
        else: hi=mid
    return (lo+hi)/2

def convert_depth(c, to_units):
    if to_units=='absolute':
        return depth_mm(c,c.relative/100)
    return 100*actual_depth(c)

def corner_radius(c):
    if c.sizing=='Radius':
        aspect=c.width/c.height
        h=c.radius*2/sqrt(aspect*aspect+1)
        w=aspect*h
    else:
        w,h=c.width,c.height
    half=min(w,h)/2
    r=half*c.corner_relative/100 if c.units=='relative' else c.corner_absolute
    if not 0<=r<=half:
        raise ValueError('Corner radius cannot exceed half the shorter side.')
    return r

def rounded_segments(c):
    """CCW line (2 points) and arc (3 points) segments in sketch XY."""
    if c.sizing=='Radius':
        aspect=c.width/c.height
        h=c.radius*2/sqrt(aspect*aspect+1)
        w=aspect*h
    else:
        w,h=c.width,c.height
    a,b=w/2,h/2
    r=corner_radius(c)
    if r<1e-8:
        p=[(a,b),(-a,b),(-a,-b),(a,-b)]
        return [(p[i],p[(i+1)%4]) for i in range(4)]
    result=[]
    centers=[(a-r,b-r),(-a+r,b-r),(-a+r,-b+r),(a-r,-b+r)]
    angle=radians(c.rotation)
    def rotated(p):
        return rot(p,angle)
    for i,(x,y) in enumerate(centers):
        t=i*pi/2
        arc=tuple(rotated((x+r*cos(t+k*pi/4),y+r*sin(t+k*pi/4))) for k in range(3))
        if result and hypot(result[-1][-1][0]-arc[0][0],result[-1][-1][1]-arc[0][1])>1e-8:
            result.append((result[-1][-1],arc[0]))
        result.append(arc)
    if hypot(result[-1][-1][0]-result[0][0][0],result[-1][-1][1]-result[0][0][1])>1e-8:
        result.append((result[-1][-1],result[0][0]))
    return result

def point_count(c):
    symmetry=c.n if c.family in ('Wave','Twisted Star') else 4 if c.family=='Squircle' else c.complexity+1
    return symmetry*(c.quality if c.mode=='Precision' else c.segments)

def contour(c, preview=False):
    validate(c)
    n=point_count(c)
    if c.family=='Squircle' and c.corner_style=='Circular Radius':
        rounded_segments(c) # validate radius and rotation-aware arc construction
        if c.sizing=='Radius':
            aspect=c.width/c.height
            h=c.radius*2/sqrt(aspect*aspect+1)
            w=aspect*h
        else:
            w,h=c.width,c.height
        a,b=w/2,h/2
        r=corner_radius(c)
        pts=[]
        for i in range(n):
            t=TAU*i/n
            co,si=cos(t),sin(t)
            lo,hi=0.,hypot(a,b)
            for _ in range(40):
                mid=(lo+hi)/2
                x,y=abs(mid*co),abs(mid*si)
                qx,qy=x-a+r,y-b+r
                d=hypot(max(qx,0),max(qy,0))+min(max(qx,qy),0)-r
                if d<=0: lo=mid
                else: hi=mid
            x,y=rot((lo*co,lo*si),radians(c.rotation))
            pts.append((x,y))
        if c.sizing=='Radius':
            scale=c.radius/max(hypot(x,y) for x,y in pts)
            pts=[(x*scale,y*scale) for x,y in pts]
        else:
            x0,y0,x1,y1=bounds(pts)
            sx,sy=c.width/(x1-x0),c.height/(y1-y0)
            pts=[((x-(x0+x1)/2)*sx,(y-(y0+y1)/2)*sy) for x,y in pts]
        return pts
    depth=0 if c.family=='Squircle' else actual_depth(c)
    sx,sy,cx,cy=scale_data(c,depth)
    a=radians(c.rotation)
    pts=[]
    for i in range(n):
        x,y=rot(unit_point(TAU*i/n,c,depth),a)
        pts.append(((x-cx)*sx,(y-cy)*sy))
    return pts

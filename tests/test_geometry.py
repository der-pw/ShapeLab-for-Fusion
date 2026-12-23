import unittest
import sys
from dataclasses import replace
from math import hypot, isfinite, pi, cos, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'addin'))
from ShapeLab import geometry as g

class GeometryTests(unittest.TestCase):
    def test_default_four_shapes(self):
        for family in g.FAMILIES:
            c=g.Settings(family=family)
            pts=g.contour(c)
            self.assertEqual(len(pts),g.point_count(c))
            self.assertTrue(all(isfinite(v) for p in pts for v in p))
            self.assertNotEqual(pts[0],pts[-1])
            x0,y0,x1,y1=g.bounds(pts)
            self.assertAlmostEqual(x1-x0,c.width,delta=.3)
            self.assertAlmostEqual(y1-y0,c.height,delta=.3)

    def test_relative_scaling(self):
        for family in g.FAMILIES:
            c=g.Settings(family=family)
            a=g.contour(c)
            b=g.contour(replace(c,width=c.width*2,height=c.height*2))
            self.assertLess(max(hypot(x*2-u,y*2-v) for (x,y),(u,v) in zip(a,b)),1e-8)

    def test_switch_without_jump(self):
        for family in ('Wave','Pebble','Twisted Star'):
            c=g.Settings(family=family,rotation=23,relative=30)
            absolute=g.convert_depth(c,'absolute')
            other=replace(c,units='absolute',absolute=absolute)
            a,b=g.contour(c),g.contour(other)
            self.assertLess(max(hypot(x-u,y-v) for (x,y),(u,v) in zip(a,b)),.0001)
            self.assertAlmostEqual(g.convert_depth(other,'relative'),30,places=4)
            scaled=replace(other,width=236,height=212)
            self.assertAlmostEqual(g.depth_mm(scaled,g.actual_depth(scaled)),absolute,places=4)

    def test_radius(self):
        for family in g.FAMILIES:
            c=g.Settings(family=family,sizing='Radius',radius=60)
            pts=g.contour(c)
            self.assertAlmostEqual(max(hypot(*p) for p in pts),60,delta=.1)

    def test_sculpt_count(self):
        c=g.Settings(n=5,mode='Sculpt',segments=4)
        self.assertEqual(len(g.contour(c)),20)
        self.assertEqual(len(g.contour(replace(c,segments=8))),40)
        self.assertEqual(len(g.contour(replace(c,segments=12))),60)

    def test_seed(self):
        c=g.Settings(family='Pebble')
        self.assertEqual(g.contour(c),g.contour(c))
        self.assertNotEqual(g.contour(c),g.contour(replace(c,seed=43)))

    def test_wave_neutral_and_old_presets(self):
        c=g.Settings.from_dict({'family':'Wave','n':4})
        self.assertEqual((c.diagonal_ne,c.diagonal_nw),(0,0))
        for i in range(100):
            t=g.TAU*i/100
            r=1-.2*(1-(1+cos(c.n*t))/2)
            self.assertEqual(g.unit_point(t,c,.2),(r*cos(t),r*sin(t)))

    def test_wave_diagonal_directions(self):
        base=g.Settings(n=4)
        for field,angle in (('diagonal_ne',pi/4),('diagonal_nw',3*pi/4)):
            for sign in (-1,1):
                c=replace(base,**{field:sign*60})
                direction=angle if sign>0 else angle+pi
                for t,factor in ((direction,1.6),(direction+pi,1),
                                 (direction+pi/2,1)):
                    with self.subTest(field=field,sign=sign,t=t):
                        self.assertAlmostEqual(hypot(*g.unit_point(t,c,.2)),
                                               factor*hypot(*g.unit_point(t,base,.2)))
                self.assertNotEqual(g.contour(c),g.contour(base))

    def test_wave_asymmetry_sizing_and_scaling(self):
        for ne,nw in ((100,100),(-100,100),(100,-100),(-100,-100),(37,-62)):
            for mode in ('Precision','Sculpt'):
                c=g.Settings(diagonal_ne=ne,diagonal_nw=nw,rotation=23,mode=mode)
                pts=g.contour(c)
                self.assertTrue(all(isfinite(v) for p in pts for v in p))
                # Dense sampling isolates sizing from Sculpt approximation.
                depth=g.actual_depth(c)
                sx,sy,cx,cy=g.scale_data(c,depth)
                dense=[g.rot(g.unit_point(g.TAU*i/4096,c,depth),23*pi/180)
                       for i in range(4096)]
                x0,y0,x1,y1=g.bounds([((x-cx)*sx,(y-cy)*sy) for x,y in dense])
                self.assertAlmostEqual(x1-x0,c.width)
                self.assertAlmostEqual(y1-y0,c.height)
                doubled=g.contour(replace(c,width=c.width*2,height=c.height*2))
                self.assertLess(max(hypot(2*x-u,2*y-v) for (x,y),(u,v) in zip(pts,doubled)),1e-8)
            radius=replace(c,sizing='Radius',mode='Precision')
            self.assertAlmostEqual(max(hypot(*p) for p in g.contour(radius)),c.radius,delta=.1)

    def test_wave_asymmetry_depth_conversion_and_persistence(self):
        c=g.Settings(diagonal_ne=65,diagonal_nw=-40,rotation=19)
        absolute=g.convert_depth(c,'absolute')
        converted=replace(c,units='absolute',absolute=absolute)
        self.assertLess(max(hypot(x-u,y-v) for (x,y),(u,v) in
                            zip(g.contour(c),g.contour(converted))),.0001)
        self.assertEqual(g.Settings.from_dict(c.to_dict()),c)

    def test_diagonals_only_affect_wave(self):
        for family in ('Pebble','Squircle','Twisted Star'):
            c=g.Settings(family=family)
            self.assertEqual(g.contour(c),g.contour(replace(c,diagonal_ne=100,diagonal_nw=-100)))

    def test_invalid_diagonals(self):
        for field in ('diagonal_ne','diagonal_nw'):
            for value in (-100.1,100.1,float('nan'),float('inf')):
                with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                    g.contour(replace(g.Settings(),**{field:value}))

    def test_true_corner_radius(self):
        for r in (0,12,53):
            c=g.Settings(family='Squircle',corner_style='Circular Radius',units='absolute',corner_absolute=r)
            seg=g.rounded_segments(c)
            for i,s in enumerate(seg):
                self.assertLess(hypot(s[-1][0]-seg[(i+1)%len(seg)][0][0],s[-1][1]-seg[(i+1)%len(seg)][0][1]),1e-7)
                if len(s)==3:
                    self.assertAlmostEqual(hypot(s[0][0]-s[-1][0],s[0][1]-s[-1][1]),r*2**.5,places=7)
            x0,y0,x1,y1=g.bounds([p for s in seg for p in s])
            self.assertAlmostEqual(x1-x0,c.width,places=7)
            self.assertAlmostEqual(y1-y0,c.height,places=7)

    def test_invalid_depth(self):
        with self.assertRaises(ValueError):
            g.contour(g.Settings(units='absolute',absolute=500))
        with self.assertRaises(ValueError):
            g.rounded_segments(g.Settings(family='Squircle',corner_style='Circular Radius',units='absolute',corner_absolute=60))

    def test_serialization(self):
        c=g.Settings()
        self.assertEqual(g.Settings.from_dict(c.to_dict()),c)

if __name__=='__main__': unittest.main()

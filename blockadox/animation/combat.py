"""Transient actions, generated once per Blender session on the existing pose controls."""
import bpy
from .library import b, merge, mirror, IDLE_0, build_action, PREFIX

def pose(arms, fore, torso=(0,0,0), legs=(0,0), knees=(0,0), z=0, head=0, spread=8, lean=0):
    p={'torso':b(*torso),'hips':b(ly=lean,lz=z),'head':b(head,0,-torso[2]*.55)}
    for i,s in enumerate(('R','L')):
        p['arm.'+s]=b(arms[i],spread*(1-2*i))
        p['forearm.'+s]=b(fore[i])
        p['leg.'+s]=b(legs[i])
        p['shin.'+s]=b(knees[i])
    return p

rest=IDLE_0
guard=pose((-21,-26),(-98,-86),(7,0,9),(-19,-11),(39,20),-.04,-6)
coil=pose((24,-28),(-89,-94),(24,-8,-27),(-40,-31),(78,57),-.12,-18,14,.06)
jab=pose((-96,-15),(-3,-101),(10,0,26),(-9,-13),(22,27),-.027,-7,2,-.13)
upper=pose((-146,8),(-26,-54),(-12,3,26),(-3,-9),(13,22),.07,-7,5,-.14)
block=pose((-53,-54),(-75,-75),(10,0,0),(-25,-20),(50,38),-.062,-7,-11)
dodge=pose((27,-40),(-79,-65),(-31,19,-18),(-28,-29),(51,60),-.09,20,19,.25)
charge=pose((18,18),(-81,-81),(19,0,0),(-27,-27),(55,55),-.09,-8,24)
release=pose((-94,-94),(-3,-3),(9,0,0),(-14,-23),(26,47),-.045,-10,-16)
star=pose((3,3),(-18,-18),(-12,0,0),(-9,-5),(13,10),.075,-14,65)
recoil=pose((73,65),(-32,-29),(-28,-6,-14),(-29,-14),(42,30),.16,4,36,.38)
air=pose((-42,64),(-70,-24),(-26,0,-24),(-118,-30),(9,86),.86,13,22,-.19)
up=pose((-157,-157),(-12,-12),(-8,0,0),(-53,17),(94,33),.85,5,18)
down=pose((-18,-18),(-17,-17),(57,0,0),(-61,-64),(116,119),-.32,-15,5,-.14)
dash=pose((58,-87),(-19,-41),(39,0,7),(-68,25),(79,56),-.02,-34)
lift=pose((-96,0),(-26,-11),(-5,0,10),head=-9)
fly=pose((-157,49),(-6,-8),(35,0,0),(-17,24),(24,49),.24,-31)
hover=pose((0,0),(-22,-22),(-6,0,0),(-26,-12),(46,27),.08,-7,34)
tired=pose((10,10),(-14,-14),(31,0,0),(-23,-23),(41,41),-.054,13,4)

def clip(*pairs):
    return dict(body=pairs,length=pairs[-1][0])

CLIPS={
    'uppercut':clip((0,guard),(9,coil),(14,upper),(18,upper),(28,guard)),
    'combo':clip((0,guard),(6,coil),(10,jab),(15,guard),(20,mirror(jab)),(25,coil),(31,upper),(42,guard)),
    'block':clip((0,guard),(7,block),(23,block),(30,guard)),
    'dodge':clip((0,guard),(9,dodge),(13,dodge),(23,guard)),
    'charge':clip((0,rest),(9,charge),(20,merge(charge,{'head':b(-25)})),(26,charge),(30,rest)),
    'activate':clip((0,rest),(8,charge),(14,star),(24,star),(30,rest)),
    'cast':clip((0,rest),(7,charge),(12,release),(22,release),(30,rest)),
    'knockback':clip((0,guard),(4,recoil),(10,recoil),(17,coil),(26,guard)),
    'air_kick':clip((0,guard),(6,coil),(12,up),(17,air),(21,air),(29,coil),(36,guard)),
    'slam':clip((0,guard),(7,charge),(13,up),(19,down),(24,down),(31,rest)),
    'victory':clip((0,rest),(10,star),(17,up | {'hips':b(),'leg.L':b(),'leg.R':b(),'shin.L':b(),'shin.R':b()}),
                   (32,star),(40,rest)),
    'exhausted':clip((0,rest),(10,tired),(17,charge),(24,tired),(31,charge),(39,tired)),
    'dash':clip((0,rest),(6,coil),(10,dash),(20,mirror(dash)),(26,coil),(30,rest)),
    'lift':clip((0,rest),(7,guard),(14,lift),(24,lift),(30,rest)),
    'fly':clip((0,rest),(5,charge),(11,fly),(22,fly),(27,coil),(30,rest)),
    'hover':clip((0,rest),(9,hover),(23,hover),(30,rest)),
}

def ensure(rig):
    for name,data in CLIPS.items():
        if not bpy.data.actions.get(PREFIX+name):
            build_action(rig,name,data)

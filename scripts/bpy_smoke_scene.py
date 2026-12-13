"""Runs inside Blender: build cube/ground/light/camera, render one EEVEE frame.
Usage: blender -b --python bpy_smoke_scene.py -- <out.png> [width height]"""
import sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
out = argv[0]
w, h = (int(argv[1]), int(argv[2])) if len(argv) > 2 else (360, 640)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

bpy.ops.mesh.primitive_plane_add(size=20)
ground = bpy.context.object
gm = bpy.data.materials.new("Ground")
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.55, 0.2, 1)
ground.data.materials.append(gm)

bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1), rotation=(0, 0, 0.6))
cube = bpy.context.object
cm = bpy.data.materials.new("Cube")
cm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.35, 0.1, 1)
cube.data.materials.append(cm)

bpy.ops.object.light_add(type="SUN", rotation=(0.9, 0.0, 2.4))
bpy.context.object.data.energy = 4

world = bpy.data.worlds.new("World")
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.7, 1.0, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
scn.world = world

bpy.ops.object.camera_add(location=(5, -7, 4.5))
cam = bpy.context.object
c = cam.constraints.new("TRACK_TO")
c.target = cube
scn.camera = cam

scn.render.engine = "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = w, h
scn.render.resolution_percentage = 100
scn.eevee.taa_render_samples = 16
scn.render.image_settings.file_format = "PNG"
scn.render.filepath = out
bpy.ops.render.render(write_still=True)
print("RENDERED", out)

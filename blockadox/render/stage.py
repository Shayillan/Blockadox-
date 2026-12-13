"""Minimal reusable preview stage: sky, ground, sun, tracked camera (runs inside Blender)."""
import math

import bpy


def setup(scene, w=360, h=640, samples=8, fps=30, ground=True):
    world = bpy.data.worlds.new("BDX_World")
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.65, 0.8, 1)
    bg.inputs["Strength"].default_value = 0.6
    scene.world = world

    if ground:
        bpy.ops.mesh.primitive_plane_add(size=40)
        gm = bpy.data.materials.new("BDX_Ground")
        gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.47, 0.5, 1)
        bpy.context.object.data.materials.append(gm)

    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(-30)))
    bpy.context.object.data.energy = 2.6
    bpy.context.object.data.angle = math.radians(3)

    target = bpy.data.objects.new("BDX_CamTarget", None)
    scene.collection.objects.link(target)
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.constraints.new("TRACK_TO").target = target
    scene.camera = cam

    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.fps = fps
    r.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = samples
    scene.view_settings.view_transform = "Standard"
    return cam, target


QUALITY = {"preview": (360, 640, 16), "final": (1080, 1920, 64)}


def quality(scene, mode="preview"):
    """preview: 360x640 / 16 samples. final: 1080x1920 / 64 samples (fits 6GB VRAM with EEVEE)."""
    w, h, s = QUALITY[mode]
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.eevee.taa_render_samples = s


def label(cam, size=0.09, top=0.85):
    """Camera-parented text label. Returns the text object (set .data.body)."""
    cu = bpy.data.curves.new("BDX_Label", "FONT")
    cu.align_x = "CENTER"
    cu.size = size
    ob = bpy.data.objects.new("BDX_Label", cu)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("BDX_LabelMat")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.02, 0.03, 1)
    cu.materials.append(m)
    ob.parent = cam
    ob["bdx_top"] = top
    fit_label(ob, cam)
    return ob


def fit_label(ob, cam, dist=3.0):
    """Keep a camera-parented label near the top of frame for the camera's current lens."""
    half_h = dist * 18.0 / cam.data.lens
    ob.location = (0, ob["bdx_top"] * half_h, -dist)
    ob.data.size = 0.07 * 75 / cam.data.lens

"""Headless Phase 10 checks. Run with Blender --background --python-exit-code 1 --python tests/phase10_worlds.py."""
import sys
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from blockadox.environments import environment, props
from blockadox.render import stage
from blockadox.camera_light import lighting
from blockadox.validate.episode_check import LIGHTING

assert LIGHTING == set(lighting.PRESETS)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
stage.setup(scene, ground=False)
for i, path in enumerate(sorted(environment.SPEC_DIR.glob('*.json'))):
    spec = environment.load_spec(path.stem)
    env = environment.build(spec, (60*i, 0))
    bpy.context.view_layer.update()
    assert len(env['props']) == len(spec['props']) + len(spec.get('details', [])) + sum(
        len(group) for group in spec.get('room', {}).get('openings', {}).values())
    for key, obj in env['doors'].items():
        assert obj.parent == env['props'][key]
    for mode in ('night','mysterious','day','indoor'):
        lighting.apply(scene,mode,env,(60*i,0))
    assert all(o.data and len(o.data.vertices) for o in env['collection'].objects)
    if path.stem=='park':
        assert 'bench.0' in env['seats']
        trees = [o for o in env['props'].values() if o['bdx_prop']=='tree' and o.data.name=='P_tree']
        assert len(trees)>1 and len({o.data.name for o in trees})==1
        assert all('extra_'+str(j) in props.PROPS for j in range(1,5))
    print('PASS',path.stem,len(env['props']))
print('Meshes',len(bpy.data.meshes),'Objects',len(scene.objects),'Unique vertices',sum(len(m.vertices) for m in bpy.data.meshes))

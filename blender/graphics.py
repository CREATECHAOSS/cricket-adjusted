"""Lets Cycles draw on the computer's graphics chip: twice as fast here as the processor, and cooler, with the same picture.

In a script, after bpy.ops.wm.read_factory_settings() (which forgets the choice) and after picking Cycles:

    import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from graphics import use; use(scene)

An Intel chip needs driver 32.0.101.8306 or newer for Blender 5.3. Without a chip it can use, everything goes on the processor as before.
"""
import os
import bpy


def graphics():
    if os.environ.get('BLENDER_GPU') == '0': return False
    p = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('ONEAPI', 'OPTIX', 'CUDA', 'HIP'):
        try: found = [d for d in p.get_devices_for_type(kind) if d.type == kind]
        except Exception: continue
        if found:
            p.compute_device_type = kind
            for d in p.devices: d.use = d.type == kind
            return True
    print('No graphics chip Cycles can use: on the processor'); return False


def use(sc):
    on = graphics(); sc.cycles.device = 'GPU' if on else 'CPU'; sc.cycles.denoising_use_gpu = on
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 3 if on else 7
    return on

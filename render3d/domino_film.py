"""Общее для сцен с движением (motion_scenes.py): куда смотрит камера и настройки рендера.

Имя модуля — от фильма «40 condom cases. One push.» (22.12): чехлы падали на камне у закатного моря. Фильма больше нет:
«Я не хочу полностью 3д ролики» (22.12), «Убери 3д motion с водой. Не добавляй ее никогда» (24.12). Текст двух функций
ниже входит в ключ рендера сцен sc_mo_*: правка перерисует их все."""
from __future__ import annotations

FPS = 30
W, H = 1080, 1920


def look_quat(pos, tgt):
    from mathutils import Matrix, Vector
    d = (Vector(tgt) - Vector(pos)).normalized()
    right = d.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(d)
    return Matrix((right, up, -d)).transposed().to_quaternion()


def settings(sc, res: float, spp: int, blur: bool = True):
    import bpy
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", spp, True, 0.02
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 5, 3, 3, 0
    c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 4.0, False, False
    # с True Cycles на отдельных кадрах освещал тронувшийся чехол по старой позе — чёрный чехол мелькал белым
    sc.render.use_persistent_data = False
    sc.render.use_motion_blur, sc.render.motion_blur_shutter = blur, 0.5
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = int(round(res * 100))
    sc.render.fps = FPS
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 40
    bpy.context.scene.render.threads_mode = "AUTO"

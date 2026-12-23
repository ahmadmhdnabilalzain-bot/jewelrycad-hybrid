"""Blender (Cycles) side of engine/render.py: build the studio scene from a JSON config and render each camera.

Run by engine/render.py, never by hand:
    <python with the bpy wheel> render/scene.py scene.json
    blender -b --factory-startup -P render/scene.py -- scene.json

All decisions (pose, materials, framing, light placement) are made in engine/render.py, where they are tested
without Blender; this file only turns the config into Blender data. Units: 1 Blender unit = 1 mm.
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector


def config_path() -> str:
    argv = sys.argv
    return argv[argv.index("--") + 1] if "--" in argv else argv[-1]


def add_mesh(name: str, npz: str):
    """A mesh from the arrays engine/render.py wrote: V, F and, for a smooth surface, N (one normal per corner)."""
    d = np.load(npz)
    V, F = d["V"].astype(np.float32), d["F"].astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True)
    if "N" in d:
        me.shade_smooth()
        normals = me.attributes.new("custom_normal", "FLOAT_VECTOR", "CORNER")  # engine/render_normals.py
        normals.data.foreach_set("vector", d["N"].astype(np.float32).ravel())
    else:
        me.shade_flat()
    me.validate(clean_customdata=False)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _nodes(mat):
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return nt, nt.nodes, nt.links


def metal_material(name: str, m: dict):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    if m.get("edge_tint"):
        # measured colour (render/library.py: CIELAB of the standard gold colours → F0) with the conductor's own
        # grazing-angle tint (F82), Blender's Metallic BSDF in F82 mode
        p = N.new("ShaderNodeBsdfMetallic")
        p.fresnel_type = "F82"
        p.distribution = "MULTI_GGX"
        p.inputs["Base Color"].default_value = (*m["f0"], 1.0)
        p.inputs["Edge Tint"].default_value = (*m["edge_tint"], 1.0)
        p.inputs["Roughness"].default_value = m["roughness"]
        if m.get("finish"):
            L.new(polish_normal(N, L, m["finish"]), p.inputs["Normal"])
        _seat_shadow(N, L, p.outputs["BSDF"], out)
        return mat
    if m.get("nk"):
        # measured complex IOR (engine/render.py NK): the Metallic BSDF's physical-conductor Fresnel
        p = N.new("ShaderNodeBsdfMetallic")
        p.fresnel_type = "PHYSICAL_CONDUCTOR"
        p.distribution = "MULTI_GGX"
        p.inputs["IOR"].default_value = tuple(m["nk"][0])
        p.inputs["Extinction"].default_value = tuple(m["nk"][1])
        p.inputs["Roughness"].default_value = m["roughness"]
        _seat_shadow(N, L, p.outputs["BSDF"], out)
        return mat
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*m["color"], 1.0)
    p.inputs["Metallic"].default_value = 1.0
    p.inputs["Roughness"].default_value = m["roughness"]
    p.inputs["Specular Tint"].default_value = (*m["tint"], 1.0)  # F82 edge tint for metals
    _seat_shadow(N, L, p.outputs["BSDF"], out)
    return mat


def polish_normal(N, L, f: dict):
    """The finish of a hand-polished casting, in the shading only (the geometry stays the delivered one): every razor
    edge mirrors a highlight as if broken by `edge_mm`, and the surface waves by `wave_um` over `wave_mm`, so a flat
    face never mirrors the studio as ruler-straight as a computer's plane."""
    bevel = N.new("ShaderNodeBevel")
    bevel.samples = f["edge_samples"]
    bevel.inputs["Radius"].default_value = f["edge_mm"]
    coord = N.new("ShaderNodeTexCoord")
    wave = N.new("ShaderNodeTexNoise")
    wave.inputs["Scale"].default_value = 1.0 / f["wave_mm"]
    wave.inputs["Detail"].default_value = 1.0
    L.new(coord.outputs["Object"], wave.inputs["Vector"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = f["wave_um"] / 1000.0
    L.new(wave.outputs["Fac"], bump.inputs["Height"])
    L.new(bevel.outputs["Normal"], bump.inputs["Normal"])
    return _parallax(N, L, bump.outputs["Normal"], f["centre"], f["tent_mm"])


def _parallax(N, L, normal, centre, distance: float):
    """The mirror image of a studio `distance` away, from an environment map: a point P off the piece's centre sees the
    studio turned by P / distance, which is the normal turned by half of that."""
    geo = N.new("ShaderNodeNewGeometry")
    off = N.new("ShaderNodeVectorMath")
    off.operation = "SUBTRACT"
    L.new(geo.outputs["Position"], off.inputs[0])
    off.inputs[1].default_value = centre
    tilt = N.new("ShaderNodeVectorMath")
    tilt.operation = "MULTIPLY_ADD"
    L.new(off.outputs["Vector"], tilt.inputs[0])
    tilt.inputs[1].default_value = (0.5 / distance,) * 3
    L.new(normal, tilt.inputs[2])
    unit = N.new("ShaderNodeVectorMath")
    unit.operation = "NORMALIZE"
    L.new(tilt.outputs["Vector"], unit.inputs[0])
    return unit.outputs["Vector"]


SEAT_GREY = 0.6


def _seat_shadow(N, L, bsdf, out):
    """Metal seen through a stone (its seat, the bezel and the cup under the pavilion) renders as a neutral grey
    mirror, as the shadowed seat under a real stone reads. Lit by the studio through the stone in full gold, it
    filled every leaking pavilion ray (half of them at the hero's 22°, CZ) with gold, and a white centre in a yellow
    bezel read champagne (#194 review, H1); black instead left the stones dead grey."""
    lp = N.new("ShaderNodeLightPath")
    gt = N.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.5
    L.new(lp.outputs["Transmission Depth"], gt.inputs[0])
    dark = N.new("ShaderNodeBsdfGlossy")
    dark.inputs["Color"].default_value = (SEAT_GREY, SEAT_GREY, SEAT_GREY, 1.0)
    dark.inputs["Roughness"].default_value = 0.05
    mix = N.new("ShaderNodeMixShader")
    L.new(gt.outputs["Value"], mix.inputs["Fac"])
    L.new(bsdf, mix.inputs[1])
    L.new(dark.outputs["BSDF"], mix.inputs[2])
    L.new(mix.outputs["Shader"], out.inputs["Surface"])


def opaque_gem_material(name: str, g: dict):
    """A polished opaque or translucent stone (onyx, turquoise, pearl, opal): a diffuse body under its own polish;
    `translucent` lets light into the body, `sheen` (nm) is the thin film that gives nacre and opal their orient."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*g["body"], 1.0)
    p.inputs["Roughness"].default_value = g["roughness"]
    p.inputs["IOR"].default_value = g["n"]
    if g.get("polarised"):  # cross-polarised: a flat fill mirrors the tent as one sheet (black enamel read grey)
        p.inputs["Specular IOR Level"].default_value = 0.0
    if g.get("translucent"):
        p.inputs["Subsurface Weight"].default_value = g["translucent"]
        p.inputs["Subsurface Radius"].default_value = (0.6, 0.5, 0.4)
        p.inputs["Subsurface Scale"].default_value = 1.0
    if g.get("sheen"):
        p.inputs["Thin Film Thickness"].default_value = g["sheen"]
        p.inputs["Thin Film IOR"].default_value = 1.33
    L.new(p.outputs["BSDF"], out.inputs["Surface"])
    return mat


POLARISER = 0.65  # share of a coloured stone's surface glare the lens filter takes away


def _polariser(N, L, glass, ior: float):
    """The polarising filter on the lens of a coloured-stone photograph: the white softboxes mirrored by the crown
    covered the body colour with grey. Only the first reflection of a camera ray is weakened."""
    lp = N.new("ShaderNodeLightPath")
    k = N.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = POLARISER
    L.new(lp.outputs["Is Camera Ray"], k.inputs[0])
    through = N.new("ShaderNodeBsdfRefraction")
    through.inputs["Roughness"].default_value = 0.0
    through.inputs["IOR"].default_value = ior
    mix = N.new("ShaderNodeMixShader")
    L.new(k.outputs["Value"], mix.inputs["Fac"])
    L.new(glass, mix.inputs[1])
    L.new(through.outputs["BSDF"], mix.inputs[2])
    return mix.outputs["Shader"]


def gem_material(name: str, g: dict):
    """A clear glass lobe at the D-line IOR carries most of the light (a clean, bright stone); the dispersion
    ("fire") is a weaker set of lobes, one per colour channel at that channel's IOR (R + G + B = white, so energy
    is kept). Fire-only lobes at full weight rendered as coloured sampling blotches after the denoiser (#194).
    Colour by Beer–Lambert volume absorption."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    fire = float(g.get("fire", 0.25))
    clear = N.new("ShaderNodeBsdfGlass")
    clear.distribution = "MULTI_GGX"
    clear.inputs["Roughness"].default_value = 0.0
    clear.inputs["IOR"].default_value = g["ior"][1]
    clear.inputs["Color"].default_value = (1 - fire, 1 - fire, 1 - fire, 1.0)
    prev = clear.outputs["BSDF"]
    for ch, ior in enumerate(g["ior"]):
        if fire <= 0:
            break
        glass = N.new("ShaderNodeBsdfGlass")
        glass.distribution = "MULTI_GGX"
        col = [0.0, 0.0, 0.0, 1.0]
        col[ch] = fire
        glass.inputs["Color"].default_value = col
        glass.inputs["Roughness"].default_value = 0.0
        glass.inputs["IOR"].default_value = ior
        add = N.new("ShaderNodeAddShader")
        L.new(prev, add.inputs[0])
        L.new(glass.outputs["BSDF"], add.inputs[1])
        prev = add.outputs["Shader"]
    if g.get("density", 0) > 0:
        prev = _polariser(N, L, prev, g["ior"][1])
    L.new(prev, out.inputs["Surface"])
    if g.get("density", 0) > 0:
        absorb = N.new("ShaderNodeVolumeAbsorption")
        # absorption colour such that `absorb` survives 1 mm: sigma = -ln(absorb); Blender takes colour and density
        sig = [-math.log(max(c, 1e-3)) for c in g["absorb"]]
        smax = max(sig) or 1.0
        absorb.inputs["Color"].default_value = (*[1.0 - s / smax for s in sig], 1.0)
        absorb.inputs["Density"].default_value = smax * g["density"]
        L.new(absorb.outputs["Volume"], out.inputs["Volume"])
    return mat


MATERIALS = {"metal": metal_material, "gem": gem_material, "opaque_gem": opaque_gem_material}


def gradient_world(N, L, out, g: dict):
    """A dark studio: the environment's radiance by elevation (below, horizon, above), so polished metal mirrors
    dark bands between the softboxes instead of a bright, flat surround."""
    coord = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(coord.outputs["Generated"], sep.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    mr = N.new("ShaderNodeMapRange")  # z of the direction, -1..1 → 0..1
    mr.inputs["From Min"].default_value = -1.0
    mr.inputs["From Max"].default_value = 1.0
    L.new(sep.outputs["Z"], mr.inputs["Value"])
    L.new(mr.outputs["Result"], ramp.inputs["Fac"])
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (*[g["below"]] * 3, 1)
    els[1].position, els[1].color = 1.0, (*[g["above"]] * 3, 1)
    mid = els.new(0.5)
    mid.color = (*[g["horizon"]] * 3, 1)
    bg = N.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0
    L.new(ramp.outputs["Color"], bg.inputs["Color"])
    if g.get("gem_white"):
        # rays that went through a stone see a bright studio (the white sweep and cards a diamond photographer
        # surrounds the stone with), so the stones show their brilliance; the metal keeps mirroring the dark room
        # Not a uniform white: a stone that only sees white reads as an even grey glass (#194, H1 centre). The tent
        # is white overhead in GEM_SECTORS bright sectors between dark ones (the photographer's black cards and the
        # camera), dark below, so facets alternate white and black: the brilliance contrast of a catalogue diamond
        lp = N.new("ShaderNodeLightPath")
        bright = N.new("ShaderNodeBackground")
        az = N.new("ShaderNodeMath")
        az.operation = "ARCTAN2"
        L.new(sep.outputs["Y"], az.inputs[0])
        L.new(sep.outputs["X"], az.inputs[1])
        k = N.new("ShaderNodeMath")
        k.operation = "MULTIPLY"
        k.inputs[1].default_value = g.get("gem_sectors", 6) / 2
        L.new(az.outputs["Value"], k.inputs[0])
        sn = N.new("ShaderNodeMath")
        sn.operation = "SINE"
        L.new(k.outputs["Value"], sn.inputs[0])
        band = N.new("ShaderNodeMapRange")  # sin > 0: a white sector; < 0: a dark card (soft 0.2 edge)
        band.inputs["From Min"].default_value = -0.1
        band.inputs["From Max"].default_value = 0.1
        band.inputs["To Min"].default_value = g.get("gem_dark", 0.04)
        band.inputs["To Max"].default_value = 1.0
        L.new(sn.outputs["Value"], band.inputs["Value"])
        up = N.new("ShaderNodeMapRange")  # overhead only: dark under the horizon, full white from z 0.25
        up.inputs["From Min"].default_value = -0.05
        up.inputs["From Max"].default_value = 0.25
        up.inputs["To Min"].default_value = g.get("gem_dark", 0.04)
        L.new(sep.outputs["Z"], up.inputs["Value"])
        tent = N.new("ShaderNodeMath")
        tent.operation = "MULTIPLY"
        L.new(band.outputs["Result"], tent.inputs[0])
        L.new(up.outputs["Result"], tent.inputs[1])
        L.new(tent.outputs["Value"], bright.inputs["Color"])
        bright.inputs["Strength"].default_value = g["gem_white"]
        gt = N.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.5
        L.new(lp.outputs["Is Transmission Ray"], gt.inputs[0])
        mix = N.new("ShaderNodeMixShader")
        L.new(gt.outputs["Value"], mix.inputs["Fac"])
        L.new(bg.outputs["Background"], mix.inputs[1])
        L.new(bright.outputs["Background"], mix.inputs[2])
        L.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        L.new(bg.outputs["Background"], out.inputs["Surface"])


def envmap_world(N, L, out, w: dict):
    """The studio as an environment map (render/library.py `tent_envmap`: softboxes, strip boxes and black flags
    painted on an equirectangular map, linear radiance, rows bottom to top), optionally with a photographic CC0
    studio HDRI added under it at `hdri_weight`. Turned per camera by the returned Mapping node."""
    px = np.load(w["envmap"]).astype(np.float32)
    h, wd = px.shape[:2]
    img = bpy.data.images.new("tent", wd, h, alpha=True, float_buffer=True)
    rgba = np.concatenate([px, np.ones((h, wd, 1), np.float32)], -1)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    coord = N.new("ShaderNodeTexCoord")
    mapping = N.new("ShaderNodeMapping")
    L.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    tex = N.new("ShaderNodeTexEnvironment")
    tex.image = img
    tex.interpolation = "Linear"
    L.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    col = tex.outputs["Color"]
    if w.get("hdri"):
        ph = N.new("ShaderNodeTexEnvironment")
        ph.image = bpy.data.images.load(w["hdri"])
        L.new(mapping.outputs["Vector"], ph.inputs["Vector"])
        sc = N.new("ShaderNodeVectorMath")
        sc.operation = "SCALE"
        sc.inputs["Scale"].default_value = w.get("hdri_weight", 0.25)
        L.new(ph.outputs["Color"], sc.inputs[0])
        add = N.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        L.new(col, add.inputs[0])
        L.new(sc.outputs["Vector"], add.inputs[1])
        col = add.outputs["Vector"]
    if w.get("gem_sectors"):
        # rays leaving a stone: the tent cut into bright and dark sectors around the camera's axis (the jeweller's
        # black cards between white ones), brighter by gem_gain, so facets alternate crisp white and black instead of
        # a milky even grey. Mapping output is camera-relative, so the pattern turns with every view.
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(mapping.outputs["Vector"], sep.inputs["Vector"])
        az = N.new("ShaderNodeMath")
        az.operation = "ARCTAN2"
        L.new(sep.outputs["Y"], az.inputs[0])
        L.new(sep.outputs["X"], az.inputs[1])
        kk = N.new("ShaderNodeMath")
        kk.operation = "MULTIPLY"
        kk.inputs[1].default_value = w["gem_sectors"] / 2
        L.new(az.outputs["Value"], kk.inputs[0])
        sn = N.new("ShaderNodeMath")
        sn.operation = "SINE"
        L.new(kk.outputs["Value"], sn.inputs[0])
        band = N.new("ShaderNodeMapRange")
        band.inputs["From Min"].default_value = -0.15
        band.inputs["From Max"].default_value = 0.15
        band.inputs["To Min"].default_value = w.get("gem_dark", 0.03)
        band.inputs["To Max"].default_value = w.get("gem_gain", 1.5)
        L.new(sn.outputs["Value"], band.inputs["Value"])
        lp0 = N.new("ShaderNodeLightPath")
        fac = N.new("ShaderNodeMapRange")  # 1 on camera/reflection rays, `band` on transmission rays
        fac.inputs["To Min"].default_value = 1.0
        L.new(lp0.outputs["Is Transmission Ray"], fac.inputs["Value"])
        L.new(band.outputs["Result"], fac.inputs["To Max"])
        gm = N.new("ShaderNodeVectorMath")
        gm.operation = "SCALE"
        L.new(col, gm.inputs[0])
        L.new(fac.outputs["Result"], gm.inputs["Scale"])
        col = gm.outputs["Vector"]
    bg = N.new("ShaderNodeBackground")
    L.new(col, bg.inputs["Color"])
    k = float(w.get("diffuse_strength", 1.0))
    if k < 1.0:
        # the sweep (the only diffuse surface) is lit mostly by the lamps above, so the piece casts a real contact
        # shadow; the tent stays at full strength in every reflection and refraction
        lp = N.new("ShaderNodeLightPath")
        st = N.new("ShaderNodeMapRange")
        st.inputs["To Min"].default_value = w.get("strength", 1.0)
        st.inputs["To Max"].default_value = w.get("strength", 1.0) * k
        L.new(lp.outputs["Is Diffuse Ray"], st.inputs["Value"])
        L.new(st.outputs["Result"], bg.inputs["Strength"])
    else:
        bg.inputs["Strength"].default_value = w.get("strength", 1.0)
    L.new(bg.outputs["Background"], out.inputs["Surface"])
    return mapping


def setup_world(w: dict):
    world = bpy.data.worlds.new("studio")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt, N, L = _nodes(world)
    out = N.new("ShaderNodeOutputWorld")
    if w.get("gradient"):
        gradient_world(N, L, out, w["gradient"])
        return None
    if w.get("envmap"):
        return envmap_world(N, L, out, w)
    white = N.new("ShaderNodeBackground")
    tint = tuple(w.get("tint", (1.0, 1.0, 1.0)))
    white.inputs["Color"].default_value = (*tint, 1)
    white.inputs["Strength"].default_value = w["white"]
    mapping = None
    if w.get("hdri"):
        tex = N.new("ShaderNodeTexEnvironment")
        tex.image = bpy.data.images.load(w["hdri"])
        coord = N.new("ShaderNodeTexCoord")
        mapping = N.new("ShaderNodeMapping")
        L.new(coord.outputs["Generated"], mapping.inputs["Vector"])
        L.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        env = N.new("ShaderNodeBackground")
        env.inputs["Strength"].default_value = w["strength"]
        col = tex.outputs["Color"]
        if w.get("tint"):
            # warm studio (#162): polished yellow gold mirrors the grey studio as olive in its mid-tones
            mul = N.new("ShaderNodeVectorMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = tint
            L.new(col, mul.inputs[0])
            col = mul.outputs["Vector"]
        if w.get("clamp"):
            # cap the bare bulbs in the HDRI: they only make pinpoint blow-outs and fireflies on polished metal
            cl = N.new("ShaderNodeVectorMath")
            cl.operation = "MINIMUM"
            cl.inputs[1].default_value = (w["clamp"],) * 3
            L.new(col, cl.inputs[0])
            L.new(cl.outputs["Vector"], env.inputs["Color"])
        else:
            L.new(col, env.inputs["Color"])
        add = N.new("ShaderNodeAddShader")
        L.new(env.outputs["Background"], add.inputs[0])
        L.new(white.outputs["Background"], add.inputs[1])
        L.new(add.outputs["Shader"], out.inputs["Surface"])
    else:
        L.new(white.outputs["Background"], out.inputs["Surface"])
    return mapping


def setup_device(c, device: str) -> str:
    """The device Cycles renders on: "CPU", or "GPU" (OptiX, else CUDA). A GPU that was asked for and is not there is an
    error: a silent fall back to the CPU would bill a GPU machine for a render hours long."""
    if device == "CPU":
        c.device = "CPU"
        return "CPU"
    if device != "GPU":
        raise ValueError(f"unknown render device {device!r}; CPU or GPU")
    prefs = bpy.context.preferences.addons["cycles"].preferences
    offered = [t[0] for t in prefs.get_device_types(bpy.context)]
    for kind in ("OPTIX", "CUDA"):
        if kind not in offered:
            continue
        prefs.compute_device_type = kind
        prefs.refresh_devices()
        found = [d for d in prefs.devices if d.type == kind]
        if found:
            for d in prefs.devices:
                d.use = d.type == kind
            c.device = "GPU"
            return f"{kind}: " + ", ".join(d.name for d in found)
    raise RuntimeError("a GPU render was asked for (render device GPU), but Cycles finds no OptiX or CUDA device here")


def setup_render(r: dict) -> str:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    device = setup_device(c, r["device"])
    if r.get("threads"):
        sc.render.threads_mode, sc.render.threads = "FIXED", int(r["threads"])
    c.samples = r["samples"]
    c.use_adaptive_sampling = True
    c.adaptive_threshold = r["adaptive_threshold"]
    c.use_denoising = r["denoise"]
    if r["denoise"]:
        c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = r["max_bounces"]
    c.glossy_bounces = r["glossy"]
    c.transmission_bounces = r["transmission"]
    c.transparent_max_bounces = 8
    c.diffuse_bounces = 2
    c.caustics_reflective = True
    c.caustics_refractive = True
    if r.get("clamp_indirect"):
        # firefly clamp (as V-Ray / KeyShot do for jewellery): the dispersion lobes of small stones and gold mirrored
        # in gold in deep crevices threw rare very bright samples that OIDN left as coloured speckle (#296, mermaid)
        c.sample_clamp_indirect = r["clamp_indirect"]
    c.seed = r["seed"]
    c.film_exposure = 1.0
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = r["size"]
    sc.cycles.use_denoising = r["denoise"]
    if r.get("denoise"):
        sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        try:
            sc.cycles.denoising_prefilter = "ACCURATE"
            sc.cycles.denoising_quality = "HIGH"
        except (AttributeError, TypeError):
            pass
        sc.cycles.denoising_use_gpu = r["device"] == "GPU"
    sc.render.resolution_percentage = 100
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.view_settings.view_transform = r["view_transform"]
    try:
        sc.view_settings.look = r["look"]
    except TypeError:
        pass
    sc.view_settings.exposure = r["exposure"]
    return device


def set_format(sc, fmt: str):
    st = sc.render.image_settings
    st.file_format = fmt
    st.color_mode = "RGBA"
    if fmt == "OPEN_EXR":
        st.color_depth = "32"
        st.exr_codec = "ZIP"
    else:
        st.color_depth = "8"


def load_linear(exr: str) -> np.ndarray:
    """EXR (linear Rec.709, premultiplied RGBA) → pixels, rows top to bottom; the file is removed."""
    img = bpy.data.images.load(exr)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    Path(exr).unlink()
    return px.reshape(h, w, 4)[::-1]


# The sweep behind the piece is soft paper with a soft shadow, yet sampling it at the picture's size was two thirds of a
# view's time (RJ-01: a 1536 px hero 117 s, 42 s with the sweep on its own). It is rendered this many pixels on the
# long side, without the piece in front of the camera, and the piece is laid over it.
SWEEP_PX = 384


def over_sweep(fg: np.ndarray, sweep: np.ndarray) -> np.ndarray:
    """The piece (premultiplied RGBA) over the sweep, enlarged bilinearly to the piece's size."""
    h, w = fg.shape[:2]
    sh, sw = sweep.shape[:2]
    y = np.clip((np.arange(h) + 0.5) * sh / h - 0.5, 0, sh - 1)
    x = np.clip((np.arange(w) + 0.5) * sw / w - 0.5, 0, sw - 1)
    y0, x0 = y.astype(int), x.astype(int)
    y1, x1 = np.minimum(y0 + 1, sh - 1), np.minimum(x0 + 1, sw - 1)
    fy, fx = (y - y0)[:, None, None].astype(np.float32), (x - x0)[None, :, None].astype(np.float32)
    up = ((sweep[y0][:, x0] * (1 - fx) + sweep[y0][:, x1] * fx) * (1 - fy)
          + (sweep[y1][:, x0] * (1 - fx) + sweep[y1][:, x1] * fx) * fy)
    out = fg + (1.0 - fg[..., 3:]) * up
    out[..., 3] = 1.0
    return out


def render_linear(path: str) -> np.ndarray:
    """One render of the scene as it stands, scene-referred."""
    sc = bpy.context.scene
    set_format(sc, "OPEN_EXR")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return load_linear(path)


def render_on_sweep(base: str, pieces, cyc, pct: int, sweep_px: int) -> tuple[np.ndarray, int]:
    """(the view, the sweep's long side in px): sweep and piece rendered apart, each at the size it needs."""
    sc = bpy.context.scene
    long_side = max(sc.render.resolution_x, sc.render.resolution_y)
    sc.render.resolution_percentage = max(1, min(pct, round(100 * sweep_px / long_side)))
    for ob in pieces:
        ob.visible_camera = False  # it still casts its shadow and shows in the paper's faint reflection
    sweep = render_linear(base + ".sweep.exr")
    for ob in pieces:
        ob.visible_camera = True
    sc.render.resolution_percentage = pct
    cyc.visible_camera = False
    sc.render.film_transparent = True
    fg = render_linear(base + ".exr")
    cyc.visible_camera = True
    sc.render.film_transparent = False
    return over_sweep(fg, sweep), max(sweep.shape[:2])


def add_card(name: str, level: float, soft=(0.0, 0.0), gem_only: bool = False):
    """A flag: a 2x2 plane only reflection and refraction rays can see, with radiance `level` (dark flags and the
    bright camera card). `soft` (per local axis, a fraction of the half-size) fades the card out towards its
    edges, so a tessellated polished surface mirrors a soft band instead of a jagged hard edge (#162)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1, 1, 1, 1)
    em.inputs["Strength"].default_value = level
    if gem_only:
        # the jeweller's light tent around the camera: seen only by rays that leave a stone (light return of the
        # gems), transparent to the metal's reflections, which keep the dark room
        lp = N.new("ShaderNodeLightPath")
        mix = N.new("ShaderNodeMixShader")
        tr = N.new("ShaderNodeBsdfTransparent")
        L.new(lp.outputs["Is Transmission Ray"], mix.inputs["Fac"])
        L.new(tr.outputs["BSDF"], mix.inputs[1])
        L.new(em.outputs["Emission"], mix.inputs[2])
        L.new(mix.outputs["Shader"], out.inputs["Surface"])
    elif max(soft) > 0:
        # opacity = fx * fy, each falling from 1 to 0 over the outer `soft` of its half-axis (smoothstep)
        coord = N.new("ShaderNodeTexCoord")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(coord.outputs["Object"], sep.inputs["Vector"])
        fac = None
        for axis, sf in zip(("X", "Y"), soft):
            ab = N.new("ShaderNodeMath")
            ab.operation = "ABSOLUTE"
            L.new(sep.outputs[axis], ab.inputs[0])
            mr = N.new("ShaderNodeMapRange")
            mr.interpolation_type = "SMOOTHSTEP"
            mr.inputs["From Min"].default_value = 1.0 - max(sf, 1e-3)
            mr.inputs["From Max"].default_value = 1.0
            mr.inputs["To Min"].default_value = 1.0
            mr.inputs["To Max"].default_value = 0.0
            L.new(ab.outputs["Value"], mr.inputs["Value"])
            if fac is None:
                fac = mr.outputs["Result"]
            else:
                mul = N.new("ShaderNodeMath")
                mul.operation = "MULTIPLY"
                L.new(fac, mul.inputs[0])
                L.new(mr.outputs["Result"], mul.inputs[1])
                fac = mul.outputs["Value"]
        mix = N.new("ShaderNodeMixShader")
        tr = N.new("ShaderNodeBsdfTransparent")
        L.new(fac, mix.inputs["Fac"])
        L.new(tr.outputs["BSDF"], mix.inputs[1])
        L.new(em.outputs["Emission"], mix.inputs[2])
        L.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        L.new(em.outputs["Emission"], out.inputs["Surface"])
    me.materials.append(mat)
    ob.visible_camera = False
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_volume_scatter = False
    return ob


def add_floor(f: dict):
    """A white studio table. In the main pass the camera does not see it (the background stays transparent
    and costs nothing) but the metal reflects it and gets its bounce light; in the shadow pass it becomes a
    shadow catcher and the piece turns invisible to the camera."""
    bpy.ops.mesh.primitive_plane_add(size=f["size"], location=(0, 0, f["z"]))
    ob = bpy.context.active_object
    ob.name = "floor"
    mat = bpy.data.materials.new("floor")
    mat.use_nodes = True
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*([f.get("albedo", 0.8)] * 3), 1.0)
    p.inputs["Roughness"].default_value = 0.6
    L.new(p.outputs["BSDF"], out.inputs["Surface"])
    ob.data.materials.append(mat)
    return ob


def add_cyc(c: dict):
    """The photographer's seamless sweep (render/library.py STUDIOS[...]["cyc"]): a floor that curves up into a
    back wall behind the piece, seen by the camera. White paper with a faint gloss (a clear coat at `coat` weight),
    so the piece stands on a soft contact shadow and a faint reflection of itself, as in a Matrix Gold / V-Ray
    catalogue render. Built in its own frame (floor z = 0, wall towards +Y) and turned to face each camera."""
    w, depth, h, r, n = c["width"], c["depth"], c["height"], c["radius"], 24
    prof = [(-depth, 0.0)]  # (y, z) profile: floor from the front, a quarter circle of radius r, the wall
    for i in range(n + 1):
        t = math.pi / 2 * i / n
        prof.append((c["wall"] - r + r * math.sin(t), r - r * math.cos(t)))
    prof.append((c["wall"], h))
    verts, faces = [], []
    for x in (-w / 2, w / 2):
        verts += [(x, y, z) for y, z in prof]
    k = len(prof)
    for i in range(k - 1):
        faces.append((i, i + 1, k + i + 1, k + i))
    me = bpy.data.meshes.new("cyc")
    me.from_pydata(verts, [], faces)
    me.shade_smooth()
    ob = bpy.data.objects.new("cyc", me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("cyc")
    mat.use_nodes = True
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*([c["albedo"]] * 3), 1.0)
    p.inputs["Roughness"].default_value = 0.8
    p.inputs["Specular IOR Level"].default_value = 0.0
    p.inputs["Coat Weight"].default_value = c.get("coat", 0.0)
    p.inputs["Coat Roughness"].default_value = c.get("coat_roughness", 0.05)
    lvl = float(c.get("glossy_level", 1.0))
    if lvl < 1.0:
        # the sweep as the metal mirrors it: dimmed to `glossy_level` (the photographer's grey card on the floor in
        # front of the piece), so the underside of a band reads as a gradient, neither white nor black
        lp = N.new("ShaderNodeLightPath")
        mul = N.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 1.0 - lvl
        L.new(lp.outputs["Is Glossy Ray"], mul.inputs[0])
        black = N.new("ShaderNodeEmission")
        black.inputs["Strength"].default_value = 0.0
        mix = N.new("ShaderNodeMixShader")
        L.new(mul.outputs["Value"], mix.inputs["Fac"])
        L.new(p.outputs["BSDF"], mix.inputs[1])
        L.new(black.outputs["Emission"], mix.inputs[2])
        L.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        L.new(p.outputs["BSDF"], out.inputs["Surface"])
    me.materials.append(mat)
    ob.visible_glossy = c.get("glossy", True)
    return ob


def _flat(name: str, colour: tuple):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt, N, L = _nodes(mat)
    out = N.new("ShaderNodeOutputMaterial")
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*colour, 1.0)
    em.inputs["Strength"].default_value = 1.0
    L.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def render_object_mask(path: str, pieces, cyc):
    """What the camera really sees, with occlusion: one sample, no bounces, stones red, metal green, the sweep and the
    world black. engine/render.py develops the stones without the gold look from it and checks the picture by it."""
    sc = bpy.context.scene
    c = sc.cycles
    keep = (c.samples, c.use_adaptive_sampling, c.use_denoising, c.max_bounces, sc.world)
    paint = {"gem": _flat("mask_gem", (1, 0, 0)), "metal": _flat("mask_metal", (0, 1, 0)),
             "sweep": _flat("mask_sweep", (0, 0, 0))}
    saved = []
    for ob in list(pieces) + ([cyc] if cyc is not None else []):
        saved.append((ob, list(ob.data.materials)))
        ob.data.materials.clear()
        set_in = ob.name.startswith(("gem_", "inlay_"))  # a fill is no metal: its colour is its own
        ob.data.materials.append(paint["sweep" if ob is cyc else "gem" if set_in else "metal"])
    w = bpy.data.worlds.new("mask_world")
    sc.world = w
    c.samples, c.use_adaptive_sampling, c.use_denoising, c.max_bounces = 1, False, False, 0
    view = sc.view_settings.view_transform
    sc.view_settings.view_transform = "Raw"
    set_format(sc, "PNG")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    sc.view_settings.view_transform = view
    for ob, mats in saved:
        ob.data.materials.clear()
        for m in mats:
            ob.data.materials.append(m)
    c.samples, c.use_adaptive_sampling, c.use_denoising, c.max_bounces, sc.world = keep


def shadow_mode(floor, pieces, on: bool):
    floor.is_shadow_catcher = on
    floor.visible_camera = on
    for ob in pieces:
        ob.visible_camera = not on


def main():
    cfg = json.loads(Path(config_path()).read_text())
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    device = setup_render(cfg["render"])
    mapping = setup_world(cfg["world"])
    pieces = []
    for o in cfg["objects"]:
        ob = add_mesh(o["name"], o["mesh"])
        pieces.append(ob)
        m = o["material"]
        mat = MATERIALS[m["type"]](o["name"], m)
        ob.data.materials.append(mat)
    floor = add_floor(cfg["floor"]) if cfg.get("floor") else None
    cyc = add_cyc(cfg["cyc"]) if cfg.get("cyc") else None
    sc = bpy.context.scene
    r = cfg["render"]
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam_data.clip_start = cfg["render"]["clip_start"]
    cam_data.clip_end = cfg["render"]["clip_end"]
    cam_data.sensor_fit = "HORIZONTAL"
    lights = {}
    timings = {"build_s": round(time.time() - t0, 2), "views": {}, "sweep_px": {}, "device": device}
    for c in cfg["cameras"]:
        t = time.time()
        cam_data.lens = c["lens_mm"]
        cam_data.sensor_width = c["sensor_mm"]
        cam_data.sensor_fit = "AUTO"  # the sensor spans the frame's long side, as engine/render.py projects
        cam_data.shift_x, cam_data.shift_y = c["shift"]
        res = c.get("resolution") or (r["size"], r["size"])
        sc.render.resolution_x, sc.render.resolution_y = int(res[0]), int(res[1])
        dof = c.get("dof")
        cam_data.dof.use_dof = bool(dof)
        if dof:
            cam_data.dof.focus_distance = dof["focus"]
            cam_data.dof.aperture_fstop = dof["fstop"]
        cam.matrix_world = Matrix.Translation(Vector(c["location"])) @ Matrix(c["rotation"]).to_4x4()
        for lj in c["lights"]:
            ob = lights.get(lj["name"])
            if lj.get("card"):
                if ob is None:
                    ob = lights[lj["name"]] = add_card(lj["name"], lj.get("level", 0.0), lj.get("soft", (0.0, 0.0)),
                                                      lj.get("gem_only", False))
                ob.matrix_world = (Matrix.Translation(Vector(lj["location"])) @ Matrix(lj["rotation"]).to_4x4()
                                   @ Matrix.Diagonal((lj["size"][0] / 2, lj["size"][1] / 2, 1, 1)))
                continue
            if ob is None:
                ld = bpy.data.lights.new(lj["name"], "AREA")
                ld.shape = "RECTANGLE"
                ob = bpy.data.objects.new(lj["name"], ld)
                bpy.context.scene.collection.objects.link(ob)
                lights[lj["name"]] = ob
            ob.data.size, ob.data.size_y = lj["size"]
            if lj.get("illuminate_only"):
                # a lamp for the sweep and the shadows only: the metal's reflections are drawn by the cards
                ob.visible_glossy = False
                ob.visible_transmission = False
            ob.data.energy = lj["power"]
            ob.matrix_world = Matrix.Translation(Vector(lj["location"])) @ Matrix(lj["rotation"]).to_4x4()
        if cyc is not None:
            cyc.matrix_world = Matrix(c["cyc_matrix"])
            cyc.hide_render = not c["sweep"]
            sc.render.film_transparent = not c["sweep"]
        if mapping is not None:
            mapping.inputs["Rotation"].default_value = Matrix(c["world_rotation"]).to_euler("XYZ")
        Path(c["out"]).parent.mkdir(parents=True, exist_ok=True)
        pct = c.get("percent", 100)
        sc.render.resolution_percentage = pct
        if floor is not None:
            shadow_mode(floor, pieces, False)
        if c.get("linear_out"):
            # scene-referred pixels: render.py meters the exposure and applies the view transform itself
            base = str(Path(c["linear_out"]).with_suffix(""))
            if cyc is not None and c["sweep"]:
                view, timings["sweep_px"][c["name"]] = render_on_sweep(base, pieces, cyc, pct,
                                                                        r.get("sweep_px", SWEEP_PX))
            else:
                view = render_linear(base + ".exr")
            np.save(c["linear_out"], view)
        else:
            set_format(sc, "PNG")
            sc.render.filepath = c["out"]
            bpy.ops.render.render(write_still=True)
        if c.get("mask_out"):
            render_object_mask(c["mask_out"], pieces, cyc)
        if floor is not None and c.get("shadow_out"):
            # soft contact shadow: low frequency, so a small, quick render is enough (upscaled in render.py)
            shadow_mode(floor, pieces, True)
            sc.render.resolution_percentage = max(1, round(cfg["floor"]["shadow_percent"] * pct / 100))
            sc.cycles.samples = cfg["floor"]["shadow_samples"]
            set_format(sc, "PNG")
            sc.render.filepath = c["shadow_out"]
            bpy.ops.render.render(write_still=True)
            sc.render.resolution_percentage = 100
            sc.cycles.samples = r["samples"]
        timings["views"][c["name"]] = round(time.time() - t, 2)
        print(f"[scene] {c['name']}: {timings['views'][c['name']]} s", flush=True)
    Path(cfg["timings_out"]).write_text(json.dumps(timings))


if __name__ == "__main__":
    main()

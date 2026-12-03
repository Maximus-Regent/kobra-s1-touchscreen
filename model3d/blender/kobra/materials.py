"""Shared material palette. Call build_all() once per scene; modules then fetch by name with get().

Colours are given as sRGB hex and converted to linear. Tune here, not in modules, so the
whole machine stays consistent.
"""
import bpy
from . import common as C

SLOT_COLORS = {1: "#F2F2EE", 2: "#9EA6B4", 3: "#212721", 4: "#0086D6"}


def build_all():
    P = C.principled
    h = C.srgb
    # S1 shell: real units are a medium metallic "space grey" (metallic-painted plastic side panels,
    # see refs/community/s1combo_front_left34_hipsterpixel.jpg); official renders look darker.
    P("S1_Charcoal", color=h("#5A5D62"), rough=0.42, metal=0.65, spec=0.5, bump="fine_texture")
    # front bezel: satin grey-silver (lighter than the sides, not mirror-bright)
    P("S1_FrameSilver", color=h("#9A9DA2"), rough=0.38, metal=0.8, aniso=0.3)
    # door: heavily smoked polycarbonate
    C.glass("S1_SmokedPC", tint=h("#3A3C40"), rough=0.0, ior=1.585, total_T=0.28)
    C.glass("S1_TopPC", tint=h("#45484D"), rough=0.0, ior=1.585, total_T=0.25, haze=0.03)
    P("Plastic_Black", color=h("#141517"), rough=0.5, spec=0.45, bump="fine_texture")
    P("Plastic_DarkGrey", color=h("#2A2C30"), rough=0.45, spec=0.45, bump="fine_texture")
    P("Plastic_LightGrey", color=h("#C7CACE"), rough=0.4, spec=0.5)
    P("PrintWhite", color=h("#F4F4F2"), rough=0.45)
    P("FritBlack", color=h("#050505"), rough=0.35)
    # ACE Pro
    P("ACE_Body", color=h("#3C3D40"), rough=0.4, metal=0.25, spec=0.5, bump="fine_texture")  # graphite
    C.glass("ACE_LidSmoke", tint=h("#8C9096"), rough=0.02, ior=1.585, total_T=0.34, haze=0.06)
    P("ACE_TraySilver", color=h("#D3D6DA"), rough=0.22, metal=1.0, aniso=0.4)
    P("Accent_Orange", color=h("#FF5A1F"), rough=0.4)
    P("Clip_Blue", color=h("#1F6FE0"), rough=0.4)
    P("Rubber", color=h("#0E0E0F"), rough=0.75)
    P("PTFE", color=h("#EDEFF0"), rough=0.25, transmission=0.55, ior=1.35)
    P("ScreenGlass", color=h("#050607"), rough=0.04, spec=0.6, coat=1.0)
    P("Metal_Rod", color=h("#D8DADC"), rough=0.12, metal=1.0)
    P("Metal_Dark", color=h("#55585C"), rough=0.35, metal=1.0)
    P("PEI_Plate", color=h("#1E1F21"), rough=0.62, spec=0.4, bump="fine_texture", bump_scale=0.001)
    P("Belt", color=h("#151515"), rough=0.7)
    P("Spool_Black", color=h("#111214"), rough=0.35, spec=0.5)
    for slot, hexc in SLOT_COLORS.items():
        # filament: slightly glossy (PETG/PLA), with fine winding texture via bump
        P(f"Filament_S{slot}", color=h(hexc), rough=0.3, spec=0.5, coat=0.3, coat_rough=0.2)
    C.emission_mat("ChamberLED", color=(1.0, 0.86, 0.72), strength=12.0)
    C.emission_mat("StatusLED_Blue", color=(0.2, 0.45, 1.0), strength=6.0)
    for m in bpy.data.materials:
        m.use_fake_user = True  # keep palette materials in the saved .blend even if unused


def get(name):
    m = bpy.data.materials.get(name)
    if m is None:
        raise KeyError(f"material {name} missing: add it to materials.build_all()")
    return m


def set_slot_color(slot, hexc):
    m = get(f"Filament_S{slot}")
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*C.srgb(hexc), 1)


def set_chamber_light(on, strength=12.0):
    m = get("ChamberLED")
    e = m.node_tree.nodes.get("Emission")
    e.inputs["Strength"].default_value = strength if on else 0.0
    for ob in bpy.data.objects:
        if ob.get("chamber_light_fill"):
            ob.hide_render = not on

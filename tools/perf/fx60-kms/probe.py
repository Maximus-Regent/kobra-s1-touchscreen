"""Report capabilities without submitting a scanout change."""
import json

from kms_display import Display


def inventory():
    display = Display(inspect_only=True)
    try:
        mode = display.original.mode
        print(json.dumps(dict(collect='inventory', master=display.master, caps=display.caps,
                              mode=dict(name=mode.name.decode(), clock_khz=mode.clock,
                                        htotal=mode.htotal, vtotal=mode.vtotal),
                              limits=display.limits, crtc=display.original.crtc_id,
                              crtc_props=display.crtc_props, connector=display.connector,
                              connector_props=display.connector_props, planes=display.planes)))
        print(json.dumps(dict(collect='vblank', sample=display.sequence())))
    finally:
        display.close()


if __name__ == '__main__':
    inventory()

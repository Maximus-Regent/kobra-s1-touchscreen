"""Export the bootscreen layer against the frozen NOFLASH/MEMGATE archive."""
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / 'integ/sprint-stack/L8-kms-idle-noflash-memgate/app'
MAIN_SHA = '0c387b4869fc4b4e558e104c3e1533fefaa1a65611313e07db036bd8229b094a'


def patch(name, before, after):
    return ''.join(unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                f'a/{name}' if before else '/dev/null', f'b/{name}', n=1))


def edit(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'expected one app anchor for {old!r}, saw {source.count(old)}')
    return source.replace(old, new, 1)


def retained_main(source):
    source = edit(source, 'from moon import Moon, file_revision, parse_hex  # noqa: E402\n',
                  'from moon import Moon, file_revision, parse_hex  # noqa: E402\n'
                  'from boot_handoff import BOOT_VIEW, BootFrame, BootOwnershipError, BootReveal, waiting_for_printer  # noqa: E402\n')
    begin = source.index('def finish_boot_player():')
    end = source.index('W, H = 800, 480', begin)
    source = source[:begin] + source[end:]
    source = edit(source, '        self.boot_frame = self.boot_pack_id = None\n',
                  '        self.boot_reveal = None\n')
    source = edit(source, """    def desired_view(self):
        if (not self.st().get('online') and not self.moon.last_online
""", """    def desired_view(self):
        state = self.st()
        reveal = self.boot_reveal
        boot_waiting = self.boot_player_pending or (self.view == BOOT_VIEW and reveal and reveal.desc is not None)
        if boot_waiting and waiting_for_printer(state) and time.monotonic() < self.initial_status_deadline:
            return BOOT_VIEW
        if (not state.get('online') and not self.moon.last_online
""")
    source = edit(source, """    def show_view(self, view):
        name = view[1]
""", """    def show_view(self, view):
        if view == BOOT_VIEW:
            if self.view == BOOT_VIEW:
                return
            bridge = View(BOOT_VIEW)
            if self.activate_view(bridge):
                self.screens[BOOT_VIEW] = bridge
                self.use_view(bridge)
                self.view = BOOT_VIEW
                return
            delete_widgets(bridge.root)
            view = self.desired_view()
        elif self.view == BOOT_VIEW:
            self.screens.pop(BOOT_VIEW, None)
        name = view[1]
""")
    source = edit(source, """        except Exception:
            self.view_failed(view, screen, previous)
""", """        except BootOwnershipError:
            raise
        except Exception:
            self.view_failed(view, screen, previous)
""")
    source = edit(source, """        if self.boot_player_pending:
            # fbdev setup maps the existing page without clearing it. Let the player
            # keep drawing until the first complete LVGL layout is ready to flush.
            self.boot_frame, self.boot_pack_id = finish_boot_player()
            self.boot_player_pending = False
        if self.snapshots is not None:
            self.snapshots.active = screen
        lv.screen_load(screen.root)
        if screen.key[0] == 'browse' and self.prebuild_at == float('inf'):
            self.prebuild_at = time.monotonic() + 2
        MOTION.request_frame()
""", """        reveal = self.finish_boot_handoff()
        if screen.key == BOOT_VIEW:
            if reveal is None or not reveal.bridge(screen.root):
                return False
            screen.root.update_layout()
        elif reveal is not None:
            if screen.key == BROWSE_VIEWS['home']:
                hero = getattr(screen, 'hero3d', None) or getattr(self, 'hero3d', None)
                reveal.reveal(screen.root, hero, MOTION, FLICK)
            else:
                reveal.cancel()
        if self.snapshots is not None:
            self.snapshots.active = screen
        lv.screen_load(screen.root)
        if screen.key[0] == 'browse' and self.prebuild_at == float('inf'):
            self.prebuild_at = time.monotonic() + 2
        MOTION.request_frame()
        return True

    def finish_boot_handoff(self):
        # Layout is complete. Claim the final fb0 frame before loading a KMS view.
        if self.boot_player_pending:
            frame = BootFrame.claim()
            self.boot_player_pending = False
            self.boot_reveal = BootReveal(lv, frame, HERE, widget_event, delete_widgets)
        return self.boot_reveal
""")
    source = edit(source, """        if self.display_pipeline is not None:
            self.display_pipeline.present(wait_all=True)
        if not self.first_frame_rendered:
""", """        scanout_ns = self.display_pipeline.present(wait_all=True) if self.display_pipeline is not None else None
        if not self.first_frame_rendered:
            reveal = self.boot_reveal
            if scanout_ns is not None and reveal and reveal.desc is not None:
                frame = reveal.frame
                startup_event('boot handoff frame=%d digest=%s last_fb0_ns=%d first_kms_ns=%d'
                              % (frame.index, frame.digest, frame.monotonic_ns, scanout_ns))
""")
    source = edit(source, 'not self.snapshots_enabled or self.boot_player_pending or not self.first_frame_rendered',
                  'not self.snapshots_enabled or self.boot_player_pending or not self.first_frame_rendered\n'
                  '                or (self.boot_reveal is not None and self.boot_reveal.desc is not None)')
    source = edit(source, """    def view_failed(self, view, failed, previous):
        if self.snapshots is not None:
""", """    def view_failed(self, view, failed, previous):
        if self.boot_reveal is not None:
            self.boot_reveal.cancel()
        if self.snapshots is not None:
""")
    source = edit(source, """        offline = self.offline_deadline()
        if offline is not None and now < offline:
""", """        offline = self.initial_status_deadline if self.view == BOOT_VIEW else self.offline_deadline()
        if offline is not None and now < offline:
""")
    return source


def main():
    main_py = BASE / 'main.py'
    assert sha256(main_py.read_bytes()).hexdigest() == MAIN_SHA
    nice = HERE.parent / 'print-live/PATCH-NICE-REBASE.diff'
    with TemporaryDirectory(prefix='boot-export-') as directory:
        ordered = Path(directory) / 'app'
        shutil.copytree(BASE, ordered)
        with nice.open() as delta:
            subprocess.run(['patch', '--batch', '--forward', '--fuzz=0', '-p1'], stdin=delta, cwd=ordered, check=True)
        source = (ordered / 'main.py').read_text()
        assert 'self.update_priority()\n            self.ui_priority.first_frame()' in source
        assert 'KOBRA_RESTORE_NICE' not in source
        parts = [patch(name, '', (HERE / name).read_text()) for name in ('boot_handoff.py', 'hero_layout.py')]
        parts.append(patch('main.py', source, retained_main(source)))
        subprocess.run([sys.executable, HERE / 'export-supervisor.py', ordered], check=True)
        parts.append((HERE / 'SUPERVISOR.diff').read_text())
    (HERE / 'PATCH-INTEG-REBASE.diff').write_text(''.join(parts))


if __name__ == '__main__':
    main()

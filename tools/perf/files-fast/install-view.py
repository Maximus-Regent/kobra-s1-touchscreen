"""Apply the Files view to the private snapshot."""
from pathlib import Path

track = Path(__file__).resolve().parent
base = (track / 'base/main.py').read_text()
start = base.index('    def files_turn(')
end = base.index('    def open_start(', start)
base = base[:start] + (track / 'files-view.txt').read_text() + '\n' + base[end:]


def insert(before, addition):
    global base
    assert base.count(before) == 1, before
    base = base.replace(before, addition + before)


base = base.replace('from moon import Moon, parse_hex', 'from moon import Moon, file_revision, parse_hex')
insert('from ui_motion import',
       'from files_thumb_pixels import HEIGHT as FILES_THUMB_H, WELL as FILES_WELL, WIDTH as FILES_THUMB_W\n')
base = base.replace('from thumb_cache import ThumbnailCache, thumbnail_source',
                    'from thumb_cache import FILES_PAGE_SIZE, ThumbnailCache, files_image_source, thumbnail_source')
insert('# ---------------------------------------------------------------- retained screens',
       'def files_hidden(widget, hidden):\n'
       '    if hidden != widget.has_flag(lv.OBJ_FLAG.HIDDEN):\n'
       '        if hidden:\n'
       '            widget.add_flag(lv.OBJ_FLAG.HIDDEN)\n'
       '        else:\n'
       '            widget.remove_flag(lv.OBJ_FLAG.HIDDEN)\n\n\n')
insert('        tab = os.environ.get(\'KOBRA_TAB\'',
       '        _thumb_cache.enable_files(\n'
       '            os.path.join(self.moon.cache_dir, \'files-xrgb-v1\'),\n'
       '            idle=lambda: not self.finger and time.monotonic() - self.last_touch >= .15)\n'
       '        self.files_thumbs = _thumb_cache.files\n')
base = base.replace("        if k == 'files':\n            self.moon.refresh_files_on_open()\n", '')
insert('            return self.next_update(now)\n', '            self.files_thumbs.pump()\n')
insert("        if self.view == BROWSE_VIEWS['controls'] and self.targets:\n",
       "        if not finger and not modal and not self.dimmed and not self._wake_pending:\n"
       "            deadline = min(deadline, self.files_thumbs.retry_deadline())\n")
insert('        if not self._wake_pending and now >= self.last_k3 + 5:\n',
       "        if not finger and not self.dimmed and not self._wake_pending and not self.modal_open() and want != BROWSE_VIEWS['files']:\n"
       "            if want[0] == 'browse' and state not in ACTIVE:\n"
       "                self.request_files_window()\n"
       "            elif state in ACTIVE:\n"
       "                self.moon.prefetch_file_metadata(())\n"
       "                self.files_thumbs.request({}, 0)\n")
base = base.replace('return (last is None or last[0] is not self._state or last[1] != self.frame_pending or',
                    "return (getattr(screen, 'files_ready', self.files_thumbs.ready) is not self.files_thumbs.ready or\n"
                    '                last is None or last[0] is not self._state or last[1] != self.frame_pending or')
base = base.replace("if now >= self.prebuild_at and now - self.last_touch >= 2 and self.view != VIEWS['offline']:",
                    "if (self.view != VIEWS['offline'] and\n"
                    "                ((BROWSE_VIEWS['files'] in self.prebuild_views and\n"
                    "                  BROWSE_VIEWS['files'] not in self.screens) or\n"
                    "                 now >= self.prebuild_at and now - self.last_touch >= 2)):")
base = base.replace('self.prebuild_views = list(BROWSE_TABS)',
                    "self.prebuild_views = [BROWSE_VIEWS['files'], *[key for key in BROWSE_TABS\n"
                    "                                                               if key != BROWSE_VIEWS['files']]]")
base = base.replace('if RAIL_W + 18 <= x < W - 18 and 124 <= y < H - 16:',
                    'if 120 <= x < 784 and 128 <= y < 464:')
base = base.replace('view.files_arrows = {}\n        view.files_ready',
                    'view.files_arrows = {delta: item[0] for delta, item in arrows.items()}\n        view.files_ready')
(track / 'app/main.py').write_text(base)

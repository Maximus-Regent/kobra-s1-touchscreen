"""Display preconverted turntable frames through the Rinkhals LVGL binding."""
import mmap
import os


FORMATS = {"argb8888": ("ARGB8888", 4), "xrgb8888": ("XRGB8888", 4),
           "rgb888": ("RGB888", 3), "rgb565": ("RGB565", 2)}


class Turntable:
    """Keep this object alive until the LVGL image is deleted or changes source."""

    def __init__(self, lv, path, width, height, pixel_format="argb8888", *, expected_frames=None):
        color_format, bytes_per_pixel = FORMATS[pixel_format]
        if width <= 0 or height <= 0:
            raise ValueError("Frame dimensions must be positive")
        self.frame_bytes = width * height * bytes_per_pixel
        self.data = self._map_pack(path, expected_frames)
        self.pixels = lv.ffi.from_buffer("const uint8_t[]", self.data)
        self.count = len(self.data) // self.frame_bytes
        # LVGL keeps pointers to source descriptors. Each frame needs its own stable
        # descriptor so set_src can invalidate the image when the pointer changes.
        self.frames = lv.ffi.new("lv_image_dsc_t[]", self.count)
        self.set_src = lv._lvgl.lv_image_set_src  # Rinkhals' Python wrapper accepts paths only.
        self._updates = 0
        for index in range(self.count):
            frame = self.frames[index]
            frame.header.magic = 0x19  # LV_IMAGE_HEADER_MAGIC
            frame.header.cf = getattr(lv.COLOR_FORMAT, color_format).value
            frame.header.w = width
            frame.header.h = height
            frame.header.stride = width * bytes_per_pixel
            frame.data_size = self.frame_bytes
            frame.data = self.pixels + index * self.frame_bytes

    def _map_pack(self, path, expected_frames):
        # Publishers replace the path with a new inode. Existing mappings
        # continue to use the original immutable pack until their last frame.
        with open(path, "rb") as source:
            size = os.fstat(source.fileno()).st_size
            if not size or size % self.frame_bytes:
                raise ValueError(f"Unexpected frame pack size: {size}")
            if expected_frames is not None and size != expected_frames * self.frame_bytes:
                raise ValueError(f"Frame pack should contain {expected_frames} frames")
            return mmap.mmap(source.fileno(), size, access=mmap.ACCESS_READ)

    def show(self, image, index):
        index %= self.count
        self.set_src(image._pointer, self.frames + index)
        if self._updates % 4 == 0:
            self.trim(index)
        self._updates += 1

    def trim(self, index, neighbors=2):
        """Release mapped pages outside the current neighborhood after a refresh.

        Linux can retain them in the reclaimable file cache. Use a separate pack
        for each light state. The normal show() path trims every fourth update.
        """
        if neighbors < 0:
            raise ValueError("Neighbor count must be nonnegative")
        if neighbors * 2 + 1 >= self.count:
            return
        page = mmap.PAGESIZE
        index %= self.count
        first = (index - neighbors) % self.count
        last = (index + neighbors) % self.count
        if first <= last:
            ranges = ((0, first), (last + 1, self.count))
        else:
            ranges = ((last + 1, first),)
        for start, end in ranges:
            offset = (start * self.frame_bytes + page - 1) // page * page
            limit = end * self.frame_bytes // page * page
            if offset < limit:
                self.data.madvise(mmap.MADV_DONTNEED, offset, limit - offset)

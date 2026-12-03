"""Cross-compile LVGL and package the shared library and its licences."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

MODE = sys.argv[1]
WORK = Path(os.environ.get("LVGL_WORK", Path.home() / "lvglbuild-work")).resolve()
SOURCE = WORK / "lvgl-src"
SYSROOT = WORK / "sysroot"
BUILD = WORK / MODE
OUTPUT = Path("artifacts") / MODE
LIBRARY = "lvgl-arm-linux-uclibc.so"

BUILD.mkdir(exist_ok=True)
OUTPUT.mkdir(parents=True, exist_ok=True)
config = (WORK / f"{MODE}-stock-conf.h").read_text()
# The stock binary passes 4096 to tiny_ttf_create, as observed in its ARM code.
changes = {
    "LV_TINY_TTF_CACHE_GLYPH_CNT": "4096",
    "LV_BUILD_EXAMPLES": "0",
    "LV_USE_BARCODE": "0",
    "LV_USE_BMP": "0",
    "LV_USE_TJPGD": "0",
    "LV_USE_THEME_MONO": "0",
}
# The stock exports include the vector demo and no other demo entry points.
changes.update({
    name: "1" if name == "LV_USE_DEMO_VECTOR_GRAPHIC" else "0"
    for name in re.findall(r"^#define (LV_USE_DEMO_[A-Z_]+)\s+[01]\b", config, re.MULTILINE)
})
if MODE == "tuned":
    changes.update({
        "LV_USE_DRAW_SW_ASM": "LV_DRAW_SW_ASM_NEON",
        "LV_USE_ASSERT_NULL": "0",
        "LV_USE_ASSERT_MALLOC": "0",
        # Keep log fields and functions in the ABI while compiling out log calls.
        "LV_LOG_LEVEL": "LV_LOG_LEVEL_NONE",
        # fbdev flushes synchronously. One full-panel buffer avoids extra chunks.
        "LV_LINUX_FBDEV_BUFFER_COUNT": "1",
        "LV_LINUX_FBDEV_BUFFER_SIZE": "480",
    })

for name, value in changes.items():
    config, count = re.subn(
        rf"^(\s*#define[ \t]+{name}[ \t]+)\S+",
        rf"\g<1>{value}",
        config,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise RuntimeError(f"Expected one definition of {name}, got {count}")
(BUILD / "lv_conf.h").write_text(config)

fpu = "neon-vfpv4" if MODE == "tuned" else "vfpv4-d16"
flags = [
    "-target", "armv7a-unknown-linux-gnueabihf",
    f"--sysroot={SYSROOT}", "-mcpu=cortex-a7", f"-mfpu={fpu}", "-mfloat-abi=hard",
    "-marm", "-O3", "-fPIC", "-fno-strict-aliasing", "-fno-short-enums",
    f"-ffile-prefix-map={WORK}=/lvgl",
    "-nostdlibinc",
    "-I", str(BUILD), "-I", str(SOURCE), "-DLV_CONF_INCLUDE_SIMPLE",
    "-Wno-unknown-warning-option", "-Wno-unused-command-line-argument",
]
cpp_headers = SYSROOT / "usr/include/c++/11.4.0"
cpp_flags = [
    "-std=gnu++17",
    "-nostdinc++",
    "-isystem", str(cpp_headers),
    "-isystem", str(cpp_headers / "arm-buildroot-linux-uclibcgnueabihf"),
    "-isystem", str(cpp_headers / "backward"),
]

neon_source = SOURCE / "src/draw/sw/blend/neon/lv_blend_neon.S"
cc = os.environ.get("LVGL_CC", "clang-18")

sources = sorted(
    path for directory in ("src", "examples", "demos")
    for path in (SOURCE / directory).rglob("*")
    if path.suffix in {".c", ".cpp", ".S"}
)


def checked(command):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        raise RuntimeError(f"{shlex.join(command)}\n{result.stdout[:6000]}")


def compile_source(path):
    obj = BUILD / "obj" / path.relative_to(SOURCE).with_suffix(".o")
    obj.parent.mkdir(parents=True, exist_ok=True)
    options = flags
    if path.suffix == ".cpp":
        options = flags + cpp_flags
    elif path.suffix == ".c":
        options = flags + ["-std=gnu99", "-Wno-implicit-function-declaration"]
    if path == neon_source and MODE == "tuned":
        # The upstream macros use typed register aliases supported by GNU as.
        asm = BUILD / "lv_blend_neon.s"
        checked([cc, *flags, "-E", "-P", str(path), "-o", str(asm)])
        checked([
            "arm-linux-gnueabihf-as", "-mcpu=cortex-a7", "-mfpu=neon-vfpv4",
            "-mfloat-abi=hard", str(asm), "-o", str(obj),
        ])
    else:
        checked([cc, *options, "-isystem", str(SYSROOT / "usr/include"), "-c", str(path), "-o", str(obj)])
    return obj


with ThreadPoolExecutor(max_workers=int(sys.argv[2])) as pool:
    objects = list(pool.map(compile_source, sources))

output_library = BUILD / LIBRARY
subprocess.run([
    os.environ.get("LVGL_LD", "ld.lld-18"),
    "-shared", "-z", "defs", "-z", "noexecstack", "--hash-style=both",
    "-o", str(output_library),
    *(str(obj) for obj in objects),
    "-L", str(SYSROOT / "lib"), "-L", str(SYSROOT / "usr/lib"),
    "-l:libstdc++.so.6", "-l:libgcc_s.so.1", "-l:libc.so.0",
    "-rpath-link", str(SYSROOT / "lib"),
], check=True)
shutil.copyfile(output_library, OUTPUT / LIBRARY)
shutil.copyfile(SOURCE / "LICENCE.txt", OUTPUT / "LICENCE.txt")
notices = []
for component in ("thorvg", "lodepng", "tiny_ttf", "lz4"):
    notice = (SOURCE / "src/libs" / component / "LICENSE.txt").read_text()
    notices.append(f"{component}\n\n{notice.rstrip()}\n")
(OUTPUT / "THIRD_PARTY_NOTICES.txt").write_text("\n".join(notices))
print(OUTPUT / LIBRARY)

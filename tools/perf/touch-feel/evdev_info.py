"""Read the Kobra panel's evdev identity, supported keys and absolute axes."""
import fcntl
import json
import os
import re
import struct
import subprocess


def read_ioctl(fd, number, size):
    buffer = bytearray(size)
    fcntl.ioctl(fd, (2 << 30) | (size << 16) | (ord('E') << 8) | number, buffer)
    return buffer


def set_bits(buffer):
    return [n for n in range(8 * len(buffer)) if buffer[n // 8] & (1 << (n % 8))]


def main():
    fd = os.open('/dev/input/event0', os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        name = read_ioctl(fd, 0x06, 128).split(b'\0')[0].decode(errors='replace')
        if name != 'fts_ts':
            raise RuntimeError(f'Unexpected input device: {name!r}')
        bus, vendor, product, version = struct.unpack('=4H', read_ioctl(fd, 0x02, 8))
        event_types = set_bits(read_ioctl(fd, 0x20, 4))
        axes = {}
        for code in set_bits(read_ioctl(fd, 0x23, 8)):
            values = struct.unpack('=6i', read_ioctl(fd, 0x40 + code, 24))
            axes[hex(code)] = dict(zip(('value', 'min', 'max', 'fuzz', 'flat', 'resolution'), values))
        kernel_log = subprocess.run(['dmesg'], text=True, capture_output=True, check=True).stdout
        if re.search(r'\bOops\b|Internal error', kernel_log):
            raise RuntimeError('Kernel log contains an oops; stop panel work')
        rates = []
        for line in kernel_log.splitlines():
            if re.search(r'\b(?:fts_ts|focaltech|fts)\b', line, re.IGNORECASE):
                rate = re.search(r'(?:report|point)\s+rate\s*[:=]\s*(\d+)\s*Hz', line, re.IGNORECASE)
                if rate:
                    rates.append((int(rate[1]), line))
        print(json.dumps(dict(name=name, bus=bus, vendor=vendor, product=product, version=version,
                              event_types=event_types, axes=axes,
                              btn_touch=330 in set_bits(read_ioctl(fd, 0x21, 96)),
                              boot_log_report_hz=rates), indent=2))
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()

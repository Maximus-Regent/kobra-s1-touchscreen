"""Unprivileged command broker for the inherited DMA descriptors."""
import ctypes as ct
from pathlib import Path
import sys


lib = ct.CDLL(str(Path(__file__).with_name('fx_rga.so')))
serve = lib.fx_serve
serve.argtypes = (ct.c_int,) * 3
serve.restype = ct.c_int
sys.exit(serve(*map(int, sys.argv[1:])))

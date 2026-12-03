"""Exercise retained stock, same-boot retirement, and a reused PID without signals."""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
import stock_ui
import stock_watch


with TemporaryDirectory(prefix='kobra-stock-watch-') as directory:
    root = Path(directory)
    proc = root / 'proc'
    boot = proc / 'sys/kernel/random/boot_id'
    boot.parent.mkdir(parents=True)
    boot.write_text('current-boot\n')
    marker = root / 'kobra-ui.wifi-boot'
    marker.write_text('current-boot\n')
    stock = proc / '42'
    stock.mkdir()
    comm = stock / 'comm'
    comm.write_text('K3SysUi\n')
    signals, repainted = [], []
    watch = stock_watch.StockWatch(root, lambda: repainted.append(True))
    with (patch.object(stock_ui, 'PROC', proc),
          patch.object(stock_watch, 'PROC', proc),
          patch.object(stock_watch, 'proc_stat', return_value=('T', '1', '197')) as stat,
          patch.object(stock_watch.os, 'kill', side_effect=lambda *row: signals.append(row)),
          patch.dict(os.environ, KOBRA_UI_RUNTIME=directory, KOBRA_RETIRE_STOCK_UI='1')):
        assert watch.poll(1) and watch.pid == 42 and not signals, 'retirement marker masked retained stock'
        stat.return_value = ('S', '1', '197')
        assert watch.poll(6) and signals == [(42, stock_watch.signal.SIGSTOP)] and repainted
        comm.write_text('different-process\n')
        assert not watch.poll(11) and len(signals) == 1, 'retired watch continued or signalled a reused PID'
        marker.write_text('previous-boot\n')
        assert stock_watch.StockWatch(root, lambda: None).poll(12), 'stale boot marker ended the watch'
    print('PASS retained stock, re-pause and redraw, same-boot retirement and PID reuse')

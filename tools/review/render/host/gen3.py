lines = ["wait 2", "py import gc", "py HIST = []"]
for it in range(24):
    for x, y in ((52,126),(52,206),(750,86),(750,86),(678,86),(229,207),(285,219),(400,338),(52,286),(52,434),(52,46)):
        lines.append("tap %d %d" % (x, y))
        lines.append("wait 0.5")
    if it % 4 == 3:
        lines.append("py gc.collect(); HIST.append((%d, rss(), nobj(), ncb(), len(M._retired_widgets) if hasattr(M, '_retired_widgets') else -1))" % (it + 1))
lines.append("echo HIST")
lines.append("echo view()")
open('s3.txt', 'w').write('\n'.join(lines) + '\n')

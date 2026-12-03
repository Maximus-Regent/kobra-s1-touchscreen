#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
patch --dry-run --batch --fuzz=0 -p1 -d /home/z/kobra/scratch/integ/stack/L14-fx60-release < retirement/RETIREMENT.diff
python3 stock-source.py stock-boot.py | python3 -c '
import ast, sys
tree = ast.parse(sys.stdin.read())
calls = [node.value.func.id for node in tree.body
         if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)]
assert calls == ["boot_once"], calls
assert any(isinstance(node, ast.FunctionDef) and node.name == "check_mmu" for node in tree.body)
print("Cold-stock wrapper includes the shared guard and only the intended entry point")'

"""Quick import test for feishu_bitable router"""
import sys
from pathlib import Path

_root = str(Path(__file__).resolve().parent.parent)
_agent_root = str(Path(_root) / "agents" / "\u91c7\u8d2dAgent")
sys.path.insert(0, _agent_root)
sys.path.insert(0, _root)

# Test basic syntax
import py_compile
bitable_path = Path(_agent_root) / "procurement_agent" / "routers" / "feishu_bitable.py"
try:
    py_compile.compile(str(bitable_path), doraise=True)
    print(f"Syntax OK")
except py_compile.PyCompileError as e:
    print(f"Syntax Error: {e}")

try:
    from procurement_agent.routers.feishu_bitable import router
    print(f"OK: prefix={router.prefix}")
    print(f"Routes: {[r.path for r in router.routes]}")
except Exception as e:
    print(f"Import FAIL: {e}")

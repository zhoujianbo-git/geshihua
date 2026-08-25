"""
设置 n8n 开机自启动（Windows）
═══════════════════════════════════════════════
使用 Windows 启动文件夹实现开机自启动 n8n
"""

import os
import sys
import shutil
from pathlib import Path

STARTUP_FOLDER = Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"))
PROJECT_DIR = Path(__file__).resolve().parent.parent
BAT_FILE = PROJECT_DIR / "start_n8n.bat"
SHORTCUT_NAME = "n8n_workflow_engine.vbs"

def create_vbs_shortcut():
    """创建 VBS 启动脚本（静默启动，不弹窗）"""
    vbs_path = STARTUP_FOLDER / SHORTCUT_NAME
    vbs_content = f'''Set WshShell = CreateObject("WScript.Shell")
WshShell.Run """{BAT_FILE}""", 7, False
Set WshShell = Nothing
'''
    vbs_path.write_text(vbs_content, encoding="utf-8")
    return vbs_path

def remove_autostart():
    """移除开机自启动"""
    vbs_path = STARTUP_FOLDER / SHORTCUT_NAME
    if vbs_path.exists():
        vbs_path.unlink()
        print(f"  ✅ 已移除自启动: {vbs_path}")
    else:
        print(f"  ℹ️ 自启动未设置")

def main():
    print("=" * 50)
    print("  n8n 开机自启动设置")
    print("=" * 50)

    if len(sys.argv) > 1 and sys.argv[1] == "--remove":
        remove_autostart()
        return

    if not BAT_FILE.exists():
        print(f"  ❌ 启动脚本不存在: {BAT_FILE}")
        sys.exit(1)

    print(f"\n  项目目录: {PROJECT_DIR}")
    print(f"  启动脚本: {BAT_FILE}")
    print(f"  启动文件夹: {STARTUP_FOLDER}")

    # 创建 VBS 静默启动脚本
    vbs_path = create_vbs_shortcut()
    print(f"\n  ✅ 自启动已设置!")
    print(f"     快捷方式: {vbs_path}")
    print(f"     开机后 n8n 将在后台静默启动")
    print(f"\n  📌 管理命令:")
    print(f"     手动启动:   双击 start_n8n.bat")
    print(f"     移除自启动: python tools/setup_n8n_autostart.py --remove")

if __name__ == "__main__":
    main()

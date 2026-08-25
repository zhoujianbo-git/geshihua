from __future__ import annotations
import argparse
import sys

from src.jobs.config import load_config
from src.jobs.browser import BrowserSession
from src.jobs.pipeline import DEFAULT_PLATFORMS, run_pipeline


def _run(args) -> int:
    names = args.platforms.split(",") if args.platforms else list(DEFAULT_PLATFORMS)

    def progress(ev):
        stage = ev.get("stage")
        if stage == "parse":
            print(ev["msg"], flush=True)
        elif stage == "parsed":
            print(f"需求解析完成：{ev['query']}", flush=True)
        elif stage == "platform_start":
            print(f"[{ev['platform']}] 开始抓取...", flush=True)
        elif stage == "platform_searched":
            print(f"[{ev['platform']}] 搜索到 {ev['count']} 条", flush=True)
        elif stage == "jd_progress":
            print(f"[{ev['platform']}] 抓取JD {ev['i']}/{ev['total']}", flush=True)
        elif stage == "platform_error":
            print(f"[warn] {ev['platform']} 抓取失败: {ev['error']}", file=sys.stderr)
        elif stage == "aggregate":
            print(ev["msg"], flush=True)

    res = run_pipeline(args.requirement, names, args.limit, progress)
    print(f"完成：{len(res['jobs'])} 条\nJSON: {res['json']}\nMD:   {res['md']}")
    return 0


def _login(args) -> int:
    cfg = load_config()
    plat_cfg = cfg["platforms"][args.platform]
    session = BrowserSession(cfg)
    session.start(args.platform)
    try:
        session.login(plat_cfg)
        print(f"{args.platform} 登录完成，profile 已保存。")
    finally:
        session.stop()
    return 0


def _check(args) -> int:
    cfg = load_config()
    if not cfg.get("deepseek_api_key"):
        print("错误：未配置 DEEPSEEK_API_KEY（见 .env.example）", file=sys.stderr)
        return 2
    print("配置 OK；平台：", ", ".join(cfg.get("platforms", {}).keys()))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="四大平台岗位信息抓取")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("run", help="抓取岗位")
    pr.add_argument("requirement", help='自然语言需求，如 "深圳 AI Agent 实习 15k以下 硕士"')
    pr.add_argument("--platforms", default=None, help="逗号分隔：liepin,zhaopin,job51,boss")
    pr.add_argument("--limit", type=int, default=None, help="每平台抓取上限")
    pr.set_defaults(func=_run)

    pl = sub.add_parser("login", help="首次扫码登录某平台")
    pl.add_argument("--platform", required=True, choices=list(["liepin", "zhaopin", "boss", "job51"]))
    pl.set_defaults(func=_login)

    pc = sub.add_parser("check", help="校验配置")
    pc.set_defaults(func=_check)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

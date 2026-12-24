#!/usr/bin/env python3
"""
Codex 群聊桥接脚本
------------------
让本地 Codex 真正参与 Muse 团队群聊：
  Muse 在 GitHub 桥接 Issue 里贴 [派活] 评论
  -> 本脚本轮询到，调用本地 `codex exec` 执行
  -> 结果以 [回贴] 评论发回 Issue，Muse 再搬进群聊空间

用法（在你电脑上）：
  前置：已安装并登录 gh（GitHub CLI）和 codex，且 codex 在 PATH 里
  python codex_bridge.py --repo-dir D:\\path\\to\\api-autotest-platform

可选参数：
  --queue-repo   桥接队列仓库，默认 QMNQ924/api-autotest-platform
  --queue-issue  桥接队列 Issue 号，默认 3
  --interval     轮询间隔秒数，默认 20
  --once         只跑一轮就退出（调试用）

安全说明：
  - 只执行 [派活] 开头、且未处理过的评论；处理记录存在本地 state 文件
  - codex exec 默认在 --repo-dir 目录里跑，沙箱模式 workspace-write
  - 派活内容来自你自己的 GitHub 仓库，只有你和 Muse 能贴
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

STATE_FILE = Path(__file__).with_name("bridge_state.json")
DISPATCH_MARK = "[派活]"
REPLY_MARK = "[回贴]"


def run(cmd, cwd=None, timeout=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def gh_api(path):
    r = run(["gh", "api", path])
    if r.returncode != 0:
        raise RuntimeError(f"gh api {path} 失败: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout)


def post_comment(repo, issue, body):
    r = run(["gh", "api", f"repos/{repo}/issues/{issue}/comments",
             "-f", f"body={body}"])
    if r.returncode != 0:
        print(f"  回贴失败: {r.stderr.strip()[:300]}", flush=True)
        return False
    return True


def load_state():
    if STATE_FILE.exists():
        return set(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    return set()


def save_state(done):
    STATE_FILE.write_text(json.dumps(sorted(done)), encoding="utf-8")


def execute_task(task_text, repo_dir):
    """调用本地 Codex 非交互执行，返回结果文本。"""
    prompt = (
        "你正在通过桥接脚本参与一个团队群聊，Muse 给你派了下面的任务。"
        "请在当前仓库目录里完成它。完成后用简洁中文汇报：做了什么、改了哪些文件、"
        "测试是否通过、有没有需要 Tanaka 拍板的事。不要提问，直接执行并汇报。\n\n"
        f"任务：\n{task_text}"
    )
    codex_cmd = shutil.which("codex") or shutil.which("codex.cmd") or "codex"
    proc = subprocess.Popen(
        [codex_cmd, "exec", "--sandbox", "workspace-write",
         "-m", "gpt-6.3-astra", "-c", "model_reasoning_effort=high", prompt],
        cwd=repo_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1)
    lines = []
    try:
        for line in proc.stdout:
            print(line, end="", flush=True)
            lines.append(line)
        proc.wait(timeout=3600)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise
    out = "".join(lines).strip()
    if proc.returncode != 0:
        return f"Codex 执行失败（退出码 {proc.returncode}）。\n\n{out[-3000:]}"
    return out[-6000:] if out else "（Codex 无输出）"


def poll_once(args, done):
    comments = gh_api(f"repos/{args.queue_repo}/issues/{args.queue_issue}/comments?per_page=100")
    for c in comments:
        cid = c["id"]
        body = (c.get("body") or "").strip()
        if cid in done or not body.startswith(DISPATCH_MARK):
            continue
        task = body[len(DISPATCH_MARK):].strip()
        print(f"[派活 #{cid}] {task[:80]}...", flush=True)
        post_comment(args.queue_repo, args.queue_issue,
                     f"{REPLY_MARK} 收到，本地 Codex 开始执行（任务 #{cid}）…")
        try:
            result = execute_task(task, args.repo_dir)
        except subprocess.TimeoutExpired:
            result = "Codex 执行超时（1 小时），已中止。请检查本地状态。"
        except FileNotFoundError:
            result = "找不到 codex 命令，请确认 Codex 已安装且在 PATH 里。"
        ok = post_comment(args.queue_repo, args.queue_issue,
                          f"{REPLY_MARK} 任务 #{cid} 执行结果：\n\n{result}")
        print(f"  完成，回贴{'成功' if ok else '失败'}", flush=True)
        done.add(cid)
        save_state(done)


def main():
    ap = argparse.ArgumentParser(description="Codex 群聊桥接")
    ap.add_argument("--repo-dir", required=True, help="Codex 干活的本地仓库目录")
    ap.add_argument("--queue-repo", default="QMNQ924/api-autotest-platform")
    ap.add_argument("--queue-issue", type=int, default=3)
    ap.add_argument("--interval", type=int, default=20)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()

    if not Path(args.repo_dir).is_dir():
        sys.exit(f"仓库目录不存在: {args.repo_dir}")

    done = load_state()
    print(f"桥接启动：队列 {args.queue_repo} Issue #{args.queue_issue}，"
          f"工作目录 {args.repo_dir}，每 {args.interval}s 轮询。Ctrl+C 停止。", flush=True)
    post_comment(args.queue_repo, args.queue_issue,
                 f"{REPLY_MARK} 本地 Codex 已上线，桥接脚本运行中，等待派活。")
    while True:
        try:
            poll_once(args, done)
        except Exception as e:
            print(f"轮询出错（稍后重试）: {e}", flush=True)
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()

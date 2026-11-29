"""Publish this repository to GitHub with one command.

Usage:
    GITHUB_TOKEN=ghp_xxx python scripts/publish.py [repo-name]

The token needs the `repo` scope. It is read from the environment only and is
never written into a file or committed. The script:
  1. detects your GitHub username,
  2. uploads the local ed25519 public key (ignores "already exists"),
  3. creates the target repository (or reuses it if it already exists),
  4. sets `origin` and pushes the `main` branch.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_KEY = Path.home() / ".ssh" / "id_ed25519_dsh.pub"
API = "https://api.github.com"


def call(method: str, path: str, token: str, **kwargs) -> dict:
    response = requests.request(
        method,
        API + path,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=25,
        **kwargs,
    )
    if response.status_code >= 400:
        raise RuntimeError(
            f"GitHub API {method} {path} -> HTTP {response.status_code}: "
            f"{response.text[:300]}"
        )
    return response.json() if response.text else {}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("请先设置 GITHUB_TOKEN 环境变量（需要 repo 权限）。", file=sys.stderr)
        return 2
    if not PUBLIC_KEY.is_file():
        print(f"找不到公钥：{PUBLIC_KEY}", file=sys.stderr)
        return 2

    repo_name = args[0] if args else "dsh-mini-agent"
    username = call("GET", "/user", token)["login"]
    public_key = PUBLIC_KEY.read_text(encoding="utf-8").strip()

    try:
        call(
            "POST",
            "/user/keys",
            token,
            json={"title": "dsh-mini-agent", "key": public_key},
        )
        print(f"已添加 SSH 公钥到 {username} 的 GitHub 账号。")
    except RuntimeError as exc:
        if "422" in str(exc):
            print("SSH 公钥已存在，跳过。")
        else:
            raise

    try:
        repo = call(
            "POST",
            "/user/repos",
            token,
            json={
                "name": repo_name,
                "private": False,
                "auto_init": False,
                "description": "Minimal command-line agent with web search and fetch tools",
            },
        )
        print(f"已创建仓库：{repo_name}")
    except RuntimeError as exc:
        if "422" in str(exc):
            repo = call("GET", f"/repos/{username}/{repo_name}", token)
            print("仓库已存在，复用。")
        else:
            raise

    subprocess.run(
        ["git", "-C", str(ROOT), "remote", "remove", "origin"],
        check=False,
        capture_output=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "remote",
            "add",
            "origin",
            f"git@github.com:{username}/{repo_name}.git",
        ],
        check=True,
    )
    subprocess.run(["git", "-C", str(ROOT), "push", "-u", "origin", "main"], check=True)
    print(f"完成：{repo['html_url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

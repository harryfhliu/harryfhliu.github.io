#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""harryliu.cn 一键发布脚本（Windows / macOS 通用，取代 rsync 方案）

用法：
  python scripts/deploy.py                 # 构建 → 镜像同步产物仓 → 两仓提交并推送 → 线上验证
  python scripts/deploy.py --dry-run       # 演练：构建后列出将新增/修改/删除的产物文件，不改盘
  python scripts/deploy.py --no-push       # 只提交，不推送
  python scripts/deploy.py --no-build      # 复用现有 dist，跳过 npx astro build
  python scripts/deploy.py -m "发布：xxx"  # 指定提交信息
  python scripts/deploy.py --wait 90       # 推送后等待秒数再验证线上（默认 45）

约定：
  - 源码仓 harry-blog-astro（分支 source）、产物仓 harryfhliu.github.io（分支 master），
    两者共用 remote git@github.com:harryfhliu/harryfhliu.github.io.git。
  - dist/ 镜像覆盖产物仓，但保留 5 个手放文件：
    CNAME / LICENSE / .nojekyll / 2026_Calendar.html / google4646d837f76d33c2.html
  - 构建页数 < 400 视为异常并中止。
"""
import argparse
import filecmp
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # harry-blog-astro
SITE = os.path.join(os.path.dirname(ROOT), 'harryfhliu.github.io')
DIST = os.path.join(ROOT, 'dist')

KEEP = {
    'CNAME',
    'LICENSE',
    '.nojekyll',
    '2026_Calendar.html',
    'google4646d837f76d33c2.html',
}
MIN_PAGES = 400
SOURCE_BRANCH = 'source'
SITE_BRANCH = 'master'
VERIFY_URLS = ['https://harryliu.cn/', 'https://harryliu.cn/tech/']


def sh(args, cwd=None):
    """执行命令，返回 (returncode, 合并输出)。"""
    p = subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    return p.returncode, p.stdout


def git(cwd, *args):
    return sh(['git', '-C', cwd, *args])


def build():
    print('→ 构建：npx astro build')
    cmd = 'npx astro build' if os.name == 'nt' else ['npx', 'astro', 'build']
    p = subprocess.run(cmd, cwd=ROOT, shell=(os.name == 'nt'),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding='utf-8', errors='replace')
    rc, out = p.returncode, p.stdout
    lines = [l for l in out.strip().splitlines() if l.strip()]
    for l in lines[-3:]:
        print('  ' + l)
    m = re.search(r'(\d+)\s+page\(s\)\s+built', out)
    pages = int(m.group(1)) if m else 0
    if rc != 0 or pages < MIN_PAGES:
        print(f'✗ 构建失败（exit={rc}, pages={pages}）')
        sys.exit(1)
    print(f'  ✓ 构建完成：{pages} 页')
    return pages


def scan(root, skip_dirs=()):
    out = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in skip_dirs]
        for f in fns:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, root).replace(os.sep, '/')
            out[rel] = full
    return out


def plan():
    dist = scan(DIST)
    site = scan(SITE, skip_dirs={'.git'})
    add, change = [], []
    for rel, full in sorted(dist.items()):
        dst = site.get(rel)
        if dst is None:
            add.append(rel)
        elif not filecmp.cmp(full, dst, shallow=False):
            change.append(rel)
    remove = sorted(r for r in site if r not in dist and r not in KEEP)
    kept = sorted(r for r in site if r not in dist and r in KEEP)
    return add, change, remove, kept


def prune_empty_dirs():
    for dp, dns, fns in os.walk(SITE, topdown=False):
        if '.git' in dp.split(os.sep):
            continue
        if not dns and not fns and dp != SITE:
            try:
                os.rmdir(dp)
            except OSError:
                pass


def apply_plan(add, change, remove):
    for rel in add + change:
        dst = os.path.join(SITE, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(DIST, rel.replace('/', os.sep)), dst)
    for rel in remove:
        p = os.path.join(SITE, rel.replace('/', os.sep))
        if os.path.exists(p):
            os.remove(p)
    prune_empty_dirs()


def commit(cwd, msg, label):
    rc, out = git(cwd, 'status', '--porcelain')
    if not out.strip():
        print(f'  · {label}：无改动')
        return False
    git(cwd, 'add', '-A')
    rc, out = git(cwd, 'commit', '-m', msg)
    if rc != 0:
        print(out)
        sys.exit(1)
    print(f'  ✓ {label} 已提交：{msg}')
    return True


def head_subject(cwd):
    rc, out = git(cwd, 'log', '-1', '--pretty=%s')
    return out.strip()


def push(cwd, branch):
    rc, out = git(cwd, 'push', 'origin', branch)
    tail = out.strip().splitlines()[-2:] if out.strip() else []
    for l in tail:
        print('  ' + l)
    if rc != 0:
        print(f'✗ 推送失败（{branch}），完整输出：\n{out}')
        sys.exit(1)
    print(f'  ✓ 已推送 {branch}')


def verify(urls, wait):
    if wait > 0:
        print(f'→ 等待 {wait}s 待 GitHub Pages 生效')
        time.sleep(wait)
    ok = True
    for u in urls:
        req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 deploy-check'})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:  # noqa: BLE001
            code = str(e)
        mark = '✓' if code == 200 else '✗'
        if code != 200:
            ok = False
        print(f'  {mark} {code}  {u}')
    return ok


def main():
    ap = argparse.ArgumentParser(description='harryliu.cn 一键发布')
    ap.add_argument('--dry-run', action='store_true', help='只演练，不改盘不提交')
    ap.add_argument('--no-build', action='store_true', help='跳过构建')
    ap.add_argument('--no-push', action='store_true', help='只提交不推送')
    ap.add_argument('-m', dest='msg', default=None, help='提交信息')
    ap.add_argument('--wait', type=int, default=45, help='推送后等待秒数（默认 45）')
    ap.add_argument('--url', action='append', default=None, help='额外验证的 URL，可重复')
    args = ap.parse_args()

    if not os.path.isdir(DIST):
        print('✗ 缺少 dist/，请先构建')
        sys.exit(1)

    if not args.no_build:
        build()

    add, change, remove, kept = plan()
    print(f'→ 产物对比：新增 {len(add)}，修改 {len(change)}，删除 {len(remove)}，保留 {len(kept)}')
    for rel in add[:15]:
        print('  + ' + rel)
    if len(add) > 15:
        print(f'  + ... 其余 {len(add) - 15} 个')
    for rel in change[:15]:
        print('  ~ ' + rel)
    if len(change) > 15:
        print(f'  ~ ... 其余 {len(change) - 15} 个')
    for rel in remove[:15]:
        print('  - ' + rel)
    if len(remove) > 15:
        print(f'  - ... 其余 {len(remove) - 15} 个')
    if kept:
        print('  = 保留：' + ' / '.join(kept))

    if args.dry_run:
        print('（--dry-run：未改动任何文件）')
        return

    apply_plan(add, change, remove)
    print(f'→ 已同步到产物仓（+{len(add)} ~{len(change)} -{len(remove)}）')

    src_subject = head_subject(ROOT).replace('发布：', '')
    src_msg = args.msg or '更新：同步站点内容'
    site_msg = args.msg or f'发布：{src_subject}'

    print('→ 提交')
    commit(ROOT, src_msg, 'harry-blog-astro')
    commit(SITE, site_msg, 'harryfhliu.github.io')

    if args.no_push:
        print('（--no-push：未推送）')
        return

    print('→ 推送')
    push(ROOT, SOURCE_BRANCH)
    push(SITE, SITE_BRANCH)

    urls = list(VERIFY_URLS) + (args.url or [])
    print('→ 线上验证')
    ok = verify(urls, args.wait)
    print('✓ 发布完成' if ok else '⚠ 推送完成，但部分 URL 校验未通过（可能仍在生效中，稍后重试）')
    if not ok:
        sys.exit(2)


if __name__ == '__main__':
    main()

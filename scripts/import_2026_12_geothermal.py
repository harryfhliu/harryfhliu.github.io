# -*- coding: utf-8 -*-
"""把 E:\\Agents\\地热计算 的 6 篇新稿（4 专题 + 投资评论 + 年鉴上下篇）导入博客。

- 专题：源 md → front matter + 正文（图路径改 /img/<dir>/）
- 投资评论：源 HTML → GFM markdown（表格、图、注、列表）
- 年鉴：源 md 按「第四篇」拆上下两篇，标题层级整体降一级
可重复运行（覆盖写）。
"""
import io
import os
import re
import shutil
from html.parser import HTMLParser

SRC = r"E:\Agents\地热计算"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG = os.path.join(ROOT, "src", "content", "blog")
PUB = os.path.join(ROOT, "public", "img")


def q(s):
    return '"' + s.replace('"', '“') + '"'


def fm(title, subtitle, date, tags, header_img):
    lines = [
        "---",
        "title: " + q(title),
        "subtitle: " + q(subtitle),
        "date: " + date,
        'author: "沐杰"',
        'header-img: "' + header_img + '"',
        "tags:",
    ]
    lines += ['  - "' + t + '"' for t in tags]
    lines += ["catalog: true", "category: tech", "", "---", ""]
    return "\n".join(lines)


def write(slug, text):
    p = os.path.join(BLOG, slug + ".md")
    io.open(p, "w", encoding="utf-8", newline="\n").write(text)
    print("  wrote", os.path.basename(p), len(text), "chars")


def copy_imgs(names, dirname):
    if not names:
        return
    d = os.path.join(PUB, dirname)
    os.makedirs(d, exist_ok=True)
    for n in names:
        shutil.copy2(os.path.join(SRC, "figures_专题_2026-12", n), os.path.join(d, n))
        print("  img", dirname + "/" + n)


# ---------- 1. 四篇专题 ----------
SPECIALS = [
    dict(
        slug="地热井里炼出电池级锂",
        src="地热专题_热锂联产_2026-12.md",
        img_dir="2026-geo-lithium",
        imgs=[],
        title="地热井里“炼”出电池级锂：热锂联产的产业拐点到了吗",
        subtitle="热锂联产的经济账、两条技术路线的分野，以及中国在其中的位置",
        date="2026-12-15",
        tags=["地热能", "地热提锂", "关键矿产", "新能源"],
        header="img/post-bg-jade-lithium.jpg",
    ),
    dict(
        slug="1吉瓦协议绑定数据中心",
        src="地热专题_EGS数据中心_2026-12.md",
        img_dir="2026-geo-egs",
        imgs=[],
        title="1 吉瓦协议绑定数据中心：AI 用电荒，把地热推到了哪一步",
        subtitle="从 Ormat 的 1 吉瓦开发协议看地热发电离商业化还有多远",
        date="2026-12-15",
        tags=["地热能", "增强型地热系统", "数据中心", "地热发电"],
        header="img/post-bg-jade-network.jpg",
    ),
    dict(
        slug="水热型地热供暖ccer方法学全拆解",
        src="地热专题_CCER方法学_2026-12.md",
        img_dir="2026-geo-ccer",
        imgs=["ccer_fig1.png", "ccer_fig2.png", "ccer_fig3.png"],
        title="水热型地热供暖拿到“碳资产入场券”：CCER方法学全拆解",
        subtitle="核算逻辑、收益账本、五道合规闸门与项目业主的三步清单",
        date="2026-12-21",
        tags=["地热能", "CCER", "碳市场", "地热供暖"],
        header="img/post-bg-jade-carbon.jpg",
    ),
    dict(
        slug="4050米地热井取热不取水",
        src="地热专题_西安研究院4050米井_2026-12.md",
        img_dir="2026-geo-well4050",
        imgs=["well4050_fig1.png", "well4050_fig2.png", "well4050_fig3.png"],
        title="4050米井延米取热≥380瓦：中深层“取热不取水”走到哪一步",
        subtitle="380 瓦/米是什么口径、能不能直接算产能、经济上能否闭环",
        date="2026-12-21",
        tags=["地热能", "中深层地热", "取热不取水", "地热供暖"],
        header="img/post-bg-jade-deepwell.jpg",
    ),
]


def import_specials():
    for it in SPECIALS:
        s = io.open(os.path.join(SRC, it["src"]), encoding="utf-8").read().replace("\r\n", "\n")
        s = re.sub(r"^# .*\n", "", s, count=1).lstrip("\n")
        s = s.replace("](figures_专题_2026-12/", "](/img/%s/" % it["img_dir"])
        copy_imgs(it["imgs"], it["img_dir"])
        body = fm(it["title"], it["subtitle"], it["date"], it["tags"], it["header"]) + "\n" + s
        write(it["slug"], body)


# ---------- 2. 投资评论 HTML → md ----------
VOID = {"img", "br", "meta", "link", "hr", "input", "col"}


class Node:
    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []
        self.parent = None


class Dom(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs)
        n.parent = self.cur
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        n = Node(tag, attrs)
        n.parent = self.cur
        self.cur.children.append(n)

    def handle_endtag(self, tag):
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def inline(n):
    parts = []
    for c in n.children:
        if isinstance(c, str):
            parts.append(c)
        elif c.tag == "strong":
            parts.append("**" + inline(c) + "**")
        elif c.tag == "em":
            parts.append("*" + inline(c) + "*")
        elif c.tag == "br":
            parts.append(" ")
        elif c.tag == "a":
            parts.append("[" + inline(c) + "](" + c.attrs.get("href", "") + ")")
        elif c.tag == "code":
            parts.append("`" + inline(c) + "`")
        else:
            parts.append(inline(c))
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def child_nodes(n):
    return [c for c in n.children if isinstance(c, Node)]


def render_table(tbl):
    rows = []
    # 所有 tr（含 thead/tbody 内）
    def collect_tr(node, acc):
        for c in node.children:
            if isinstance(c, Node):
                if c.tag == "tr":
                    acc.append(c)
                elif c.tag in ("thead", "tbody", "tfoot"):
                    collect_tr(c, acc)
    trs = []
    collect_tr(tbl, trs)
    for tr in trs:
        cells = []
        for c in child_nodes(tr):
            if c.tag in ("td", "th"):
                cells.append(inline(c).replace("|", "\\|"))
        rows.append(cells)
    if not rows:
        return ""
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * ncol]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)


def render_list(node):
    ordered = node.tag == "ol"
    out = []
    i = 0
    for c in child_nodes(node):
        if c.tag == "li":
            i += 1
            txt = inline(c)
            out.append(("%d. " % i if ordered else "- ") + txt)
    return "\n".join(out)


def render_block(n, img_dir):
    cls = n.attrs.get("class", "")
    if n.tag == "div":
        if "leadbox" in cls:
            return "> " + inline(n)
        if "cards" in cls:
            rows = []
            for card in child_nodes(n):
                v = l = note = ""
                for c in child_nodes(card):
                    cc = c.attrs.get("class", "")
                    if cc == "v":
                        v = inline(c)
                    elif cc == "l":
                        l = inline(c)
                    elif cc == "n":
                        note = inline(c)
                rows.append((l, v, note))
            out = ["| 指标 | 数值 | 说明 |", "|---|---|---|"]
            out += ["| %s | %s | %s |" % r for r in rows]
            return "\n".join(out)
        if "fig" in cls:
            img = [c for c in child_nodes(n) if c.tag == "img"][0]
            src = os.path.basename(img.attrs["src"])
            return "![%s](/img/%s/%s)" % (img.attrs.get("alt", ""), img_dir, src)
        if "note" in cls:
            return "> **注：** " + inline(n)
        if "sign" in cls:
            return "---\n\n*" + inline(n) + "*"
        if "head" in cls or "cover" in cls:
            return None
        if "body" in cls:
            parts = [render_block(c, img_dir) for c in child_nodes(n)]
            return "\n\n".join(p for p in parts if p)
        # 其它 div 当块
        parts = [render_block(c, img_dir) for c in child_nodes(n)]
        return "\n\n".join(p for p in parts if p)
    if n.tag in ("h1", "h2", "h3", "h4"):
        lvl = int(n.tag[1])
        return "#" * min(lvl, 4) + " " + inline(n)
    if n.tag == "p":
        return inline(n)
    if n.tag == "table":
        return render_table(n)
    if n.tag in ("ul", "ol"):
        return render_list(n)
    if n.tag == "img":
        if "cover" in cls:
            return "![本期封面](/img/%s/cover.png)" % img_dir
        return "![%s](/img/%s/%s)" % (n.attrs.get("alt", ""), img_dir, os.path.basename(n.attrs.get("src", "")))
    if n.tag in ("hr",):
        return "---"
    # 递归兜底
    parts = [render_block(c, img_dir) for c in child_nodes(n)]
    return "\n\n".join(p for p in parts if p)


def import_review():
    html = io.open(os.path.join(SRC, "2026地热投资市场健康度评论.html"), encoding="utf-8").read()
    body = html.split("<body>", 1)[-1]
    d = Dom()
    d.feed(body)
    root = d.root
    page = None
    for c in child_nodes(root):
        if "page" in c.attrs.get("class", ""):
            page = c
    parts = []
    for c in child_nodes(page):
        if c.tag == "div" and "head" in c.attrs.get("class", ""):
            continue
        r = render_block(c, "2026-geo-invest")
        if r:
            parts.append(r)
    body_md = "\n\n".join(parts)
    # 图片：cover + fig1-5
    d_dir = os.path.join(PUB, "2026-geo-invest")
    os.makedirs(d_dir, exist_ok=True)
    src_imgs = os.path.join(SRC, "figures_地热投资评论_2026")
    for n in ["cover.png", "fig1.png", "fig2.png", "fig3.png", "fig4.png", "fig5.png"]:
        shutil.copy2(os.path.join(src_imgs, n), os.path.join(d_dir, n))
    title = "热在何处？——2026 中国地热投资市场健康度评论"
    subtitle = "基于全年地热产业跟踪与 120 期 A 股能源板块跟踪的交叉验证"
    body = fm(title, subtitle, "2026-12-27",
              ["地热能", "地热投资", "资本市场", "能源转型", "年度评论"],
              "img/post-bg-jade-geothermal.jpg") + "\n" + body_md + "\n"
    write("热在何处-2026中国地热投资市场健康度评论", body)


# ---------- 3. 年鉴（上下篇） ----------
def demote(s):
    s = re.sub(r"^### ", "#### ", s, flags=re.M)
    s = re.sub(r"^## ", "### ", s, flags=re.M)
    s = re.sub(r"^# ", "## ", s, flags=re.M)
    return s


def import_yearbook():
    lines = io.open(os.path.join(SRC, "2026地热年鉴_正式版.md"), encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    # 找到「# 第四篇」所在行
    cut = next(i for i, l in enumerate(lines) if l.startswith("# 第四篇"))
    up = lines[14:cut]
    down = lines[cut:]
    # 去掉上篇尾部多余分隔线
    while up and up[-1].strip() in ("", "---"):
        up.pop()
    up_head = (
        "> **2026 地热年鉴**　Geothermal Yearbook 2026  \n"
        "> 全球与中国地热产业发展年度全景记录  \n"
        "> 编制单位：地热观察 / 穹顶洞察　｜　数据截至：2026 年 12 月 17 日　｜　版本：V1.1（正式版·2026 年增量升级版）\n"
        ">\n"
        "> 本篇为上册：编制说明、年度总览、政策与产业环境、勘探开发技术、区域与重点项目。"
        "市场统计、年度台账、产业发展报告与附录见[下篇](/posts/2026地热年鉴-下/)。"
    )
    up_tail = (
        "\n\n---\n\n"
        "*《2026 地热年鉴》上篇完。下篇见[《2026 地热年鉴（下）：市场数据、产业报告与附录》](/posts/2026地热年鉴-下/)。"
        "本文由地热观察 / 穹顶洞察 采编，数据截至 2026 年 12 月 17 日。*"
    )
    # 凡例与年度总览保持原层级（## / ###），第一至三篇整体降一级
    cut1 = next(i for i, l in enumerate(up) if l.startswith("# 第一篇"))
    up_md = "\n".join(up[:cut1]).strip("\n") + "\n\n" + demote("\n".join(up[cut1:]).strip("\n"))
    up_body = up_head + "\n\n" + up_md + up_tail + "\n"
    down_head = (
        "> **2026 地热年鉴 · 下篇**　市场统计、年度台账、产业发展报告与附录  \n"
        "> 编制单位：地热观察 / 穹顶洞察　｜　数据截至：2026 年 12 月 17 日　｜　版本：V1.1（正式版·2026 年增量升级版）\n"
        ">\n"
        "> 上篇（编制说明、年度总览、政策与产业环境、勘探开发技术、区域与重点项目）见"
        "[《2026 地热年鉴（上）：政策、技术与区域格局》](/posts/2026地热年鉴-上/)。"
    )
    down_body = down_head + "\n\n" + demote("\n".join(down).strip("\n")) + "\n"

    tags = ["地热能", "地热年鉴", "年度报告", "能源政策"]
    write("2026地热年鉴-上", fm("2026 地热年鉴（上）：政策、技术与区域格局",
                               "年度全景记录 · 政策与产业环境 · 勘探开发技术 · 区域与重点项目",
                               "2026-12-17", tags, "img/post-bg-jade-geothermal.jpg") + "\n" + up_body)
    write("2026地热年鉴-下", fm("2026 地热年鉴（下）：市场数据、产业报告与附录",
                               "市场统计与年度台账 · 中国地热产业发展报告 · 大事记与数据来源",
                               "2026-12-17", tags, "img/post-bg-jade-geothermal.jpg") + "\n" + down_body)


if __name__ == "__main__":
    print("→ 专题")
    import_specials()
    print("→ 投资评论")
    import_review()
    print("→ 年鉴")
    import_yearbook()
    print("完成")

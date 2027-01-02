# -*- coding: utf-8 -*-
"""evidence_checklist — 作者过程证据清单生成器（v7.5.0，合规与溯源纵深）。

立场（与 compliance.md 一致）：风格分不是署名判定，任何分数都不能替作者
证明「人写」；署名争议靠过程证据解决。本脚本生成一份**空白待填清单**，
列出作者可自行保存的过程性材料（草稿/版本历史/写作笔记/实验记录/文献
管理/修订痕迹），只帮助整理，不伪造、不代填、不声称任何证明力。

用法：python scripts/evidence_checklist.py [-o 清单.md] [--title 文稿名]
"""
import argparse
import os
import sys

ITEMS = [
    ("草稿与版本历史", "初稿、各次修订稿、文件时间戳或版本库提交记录",
     "能显示观点如何逐步成形，而非一次性成文"),
    ("写作笔记与提纲", "手写笔记、思维导图、逐段提纲、批注",
     "体现构思路径与个人表达习惯"),
    ("实验/调研过程", "原始数据、记录本、代码与参数、失败尝试",
     "正文结论与过程材料可相互印证"),
    ("文献管理痕迹", "检索记录、阅读标注、引文笔记、参考文献导出历史",
     "显示资料来源的真实获取与消化过程"),
    ("协作与修订痕迹", "导师/合作者批注、审稿意见与逐条回复、传送记录",
     "呈现多轮人工修改的连续链条"),
]

FOOTER = (
    "> 本清单为空白整理模板，不代填、不生成证明、不替代任何机构或平台的判断。"
    "风格分是本地启发式自查度量，与署名归属无关。"
)


def build(title="未命名文稿"):
    lines = ["# 作者过程证据清单：%s" % title, "",
             "> 用途：作者自行整理写作过程材料；逐项如实勾选并填写存放位置。",
             "> 声明：本清单不构成任何证明力，也不是检测结论。", "",
             "| 类别 | 可保存的材料 | 为什么有用 | 是否已保存 | 存放位置 |",
             "| --- | --- | --- | --- | --- |"]
    for cat, what, why in ITEMS:
        lines.append("| %s | %s | %s | ☐ |  |" % (cat, what, why))
    lines += ["", "## 补充记录", "", "- 关键节点日期：", "- 参与人员（如适用）：",
              "- 其他过程材料：", "", "---", "", FOOTER]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="作者过程证据清单生成器（空白模板）")
    ap.add_argument("-o", "--output", help="输出 markdown 路径；缺省写 stdout")
    ap.add_argument("--title", default="未命名文稿", help="文稿名")
    args = ap.parse_args()
    body = build(args.title)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(body)
        print("过程证据清单 → %s" % args.output)
    else:
        sys.stdout.write(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())

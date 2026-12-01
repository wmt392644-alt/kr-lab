# -*- coding: utf-8 -*-
"""用无头 Edge 把生成的 HTML 报告截图（Windows 专用，可选步骤）。

截图会作为「项目运行截图」放进 docx 报告和 figures/ 目录。
需要本机安装 Microsoft Edge；没有 Edge 时这个脚本会提示并跳过。

为了能截到「病例」「完整推理」这些中间章节，report_html.py 会额外生成
report_cases.html / report_full.html 两个单章节页面，这里分别截图。
"""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
FIGURES = ROOT / "figures"
PROFILE = ROOT / ".edge-profile"
EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

#: (输出文件名, 输入 HTML, 窗口尺寸)
SHOTS = [
    ("fig12_html_report.png", "report.html", "1500,1000"),
    ("fig13_html_cases.png", "report_cases.html", "1500,1100"),
    ("fig14_html_fullcase.png", "report_full.html", "1500,1100"),
]


def find_edge():
    for path in EDGE_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def take_shot(edge, url, out_path, size):
    if out_path.exists():
        out_path.unlink()
    command = [
        edge, "--headless=new", "--disable-gpu", "--no-first-run",
        "--no-default-browser-check", "--hide-scrollbars",
        "--user-data-dir=%s" % PROFILE,
        "--window-size=%s" % size,
        "--screenshot=%s" % out_path,
        url,
    ]
    subprocess.run(command, capture_output=True, timeout=90)
    return out_path.exists() and out_path.stat().st_size > 0


def main():
    edge = find_edge()
    if not edge:
        print("没有找到 Microsoft Edge，跳过截图（不影响其它结果）。")
        return
    FIGURES.mkdir(exist_ok=True)
    PROFILE.mkdir(exist_ok=True)
    for name, page, size in SHOTS:
        source = OUTPUTS / page
        if not source.exists():
            print("跳过 %s：缺少 %s（请先运行 python run.py --all）" % (name, page))
            continue
        url = "file:///" + str(source).replace("\\", "/")
        ok = take_shot(edge, url, FIGURES / name, size)
        print(("截图成功：" if ok else "截图失败：") + str(FIGURES / name))


if __name__ == "__main__":
    main()

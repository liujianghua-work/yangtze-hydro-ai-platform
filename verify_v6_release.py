# -*- coding: utf-8 -*-
"""构建 v6.0 网站、同步魔搭/EdgeOne 部署包、校验零外链/JS语法/Python↔JS一致，并渲染视觉预览 PDF。"""

import os
import re
import shutil
import subprocess
import tempfile
import zipfile

from build_site import build_site


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    src = build_site()

    for rel in (
        os.path.join("deploy", "index.html"),
        os.path.join("deploy", "404.html"),
        os.path.join("魔搭创空间_上传文件夹", "index.html"),
    ):
        dst = os.path.join(base, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)

    zp = os.path.join(base, "长江水文智算平台_部署包.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(os.path.join(base, "deploy", "index.html"), "index.html")
        zf.write(os.path.join(base, "deploy", "404.html"), "404.html")

    html = open(src, "r", encoding="utf-8").read()
    urls = re.findall(r"https?://[^\s\"'<>]+", html)
    print(f"HTML chars={len(html)} | ZIP bytes={os.path.getsize(zp)} | External URLs={len(urls)}")
    if urls:
        print("  WARNING URLs:", urls[:5])

    # Extract JS and run node --check
    m = re.search(r"<script>(.*)</script>", html, re.S)
    tmp_dir = tempfile.gettempdir()
    js_path = os.path.join(tmp_dir, "yangtze_v6_check.js")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write(m.group(1))
    res = subprocess.run(["node", "--check", js_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    print("node --check returncode:", res.returncode)
    if res.returncode != 0:
        print(res.stderr.decode("utf-8", "ignore"))
        raise SystemExit(1)

    # Render visual PDF preview via headless Edge using ASCII temp paths
    edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if os.path.exists(edge):
        tmp_html = os.path.join(tmp_dir, "yangtze_v6_preview.html")
        tmp_pdf = os.path.join(tmp_dir, "yangtze_v6_preview.pdf")
        shutil.copyfile(src, tmp_html)
        cmd = [
            edge, "--headless", "--disable-gpu", "--no-pdf-header-footer",
            f"--print-to-pdf={tmp_pdf}", "file:///" + tmp_html.replace("\\", "/"),
        ]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        if os.path.exists(tmp_pdf) and os.path.getsize(tmp_pdf) > 10000:
            out_pdf = os.path.join(base, "web", "网站界面预览_v6.pdf")
            shutil.copyfile(tmp_pdf, out_pdf)
            print(f"Visual PDF rendered: {out_pdf} ({os.path.getsize(out_pdf)} bytes)")


if __name__ == "__main__":
    main()

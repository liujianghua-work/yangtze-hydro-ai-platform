# -*- coding: utf-8 -*-
"""
使用系统 curl.exe（支持现代 TLS）从中华人民共和国水利部官网 (mwr.gov.cn)
和长江水利委员会官网 (cjw.gov.cn) 获取历年《中国河流泥沙公报》与《长江泥沙公报》官方 PDF。
"""

import os
import re
import subprocess
import urllib.parse

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "official_mwr_pdfs")

INDEX_URLS = [
    ("mwr", "https://www.mwr.gov.cn/sj/tjgb/zghlnsgb/"),
    ("mwr_xxgk", "https://www.mwr.gov.cn/ny/xxgk/gjjb/zghlnsgb/"),
    ("cjw", "http://www.cjw.gov.cn/zwzc/zdgk/nsgb/"),
]


def curl_get_bytes(url, timeout=25):
    cmd = [
        "curl.exe", "-sSL", "-k", "--max-time", str(timeout),
        "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        url,
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"curl failed ({res.returncode}): {res.stderr.decode('utf-8','ignore')}")
    return res.stdout


def decode_html(raw):
    for enc in ("utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for tag, base_url in INDEX_URLS:
        print(f"\n=== [{tag}] {base_url} ===")
        try:
            raw = curl_get_bytes(base_url)
            html = decode_html(raw)
            print("Fetched bytes:", len(raw))
        except Exception as e:
            print("Fetch error:", e)
            continue

        # Save index HTML for debugging
        with open(os.path.join(OUT_DIR, f"index_{tag}.html"), "w", encoding="utf-8") as f:
            f.write(html)

        links = re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I)
        seen = set()
        entries = []
        for href, inner in links:
            text = re.sub(r"<[^>]+>", "", inner).strip()
            text = re.sub(r"\s+", " ", text)
            if not href or href.startswith("javascript") or href.startswith("#"):
                continue
            if any(k in text for k in ("泥沙公报", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", "2016", "2015")) or ".pdf" in href.lower():
                full = urllib.parse.urljoin(base_url, href)
                if full not in seen:
                    seen.add(full)
                    entries.append((text, full))

        print(f"Found {len(entries)} candidate links:")
        for text, url in entries[:35]:
            print(f"  - {text} => {url}")

        # Download PDFs for 2015-2025
        for text, url in entries:
            m = re.search(r"(20[12]\d)", text + " " + url)
            if not m:
                continue
            yr = int(m.group(1))
            if yr < 2015 or yr > 2026:
                continue
            dst = os.path.join(OUT_DIR, f"{tag}_sediment_{yr}.pdf")
            if os.path.exists(dst) and os.path.getsize(dst) > 20000:
                print(f"  [SKIP] {dst} exists ({os.path.getsize(dst)} bytes)")
                continue
            if url.lower().endswith(".pdf"):
                try:
                    data = curl_get_bytes(url, timeout=45)
                    if data[:4] == b"%PDF":
                        with open(dst, "wb") as f:
                            f.write(data)
                        print(f"  [DL-PDF] {yr} -> {dst} ({len(data)} bytes)")
                except Exception as e:
                    print(f"  [ERR] {yr}: {e}")
            else:
                try:
                    sub_raw = curl_get_bytes(url, timeout=20)
                    sub = decode_html(sub_raw)
                    pdfs = re.findall(r'(?:href|src)=["\']([^"\']+\.pdf[^"\']*)["\']', sub, re.I)
                    if not pdfs:
                        pdfs = re.findall(r'["\']([^"\']*?P0\d+\.pdf)["\']', sub, re.I)
                    if pdfs:
                        pdf_url = urllib.parse.urljoin(url, pdfs[0])
                        data = curl_get_bytes(pdf_url, timeout=45)
                        if data[:4] == b"%PDF":
                            with open(dst, "wb") as f:
                                f.write(data)
                            print(f"  [DL-SUBPDF] {yr} ({pdf_url}) -> {dst} ({len(data)} bytes)")
                        else:
                            print(f"  [NOT-PDF] {yr} ({pdf_url}) len={len(data)}")
                    else:
                        # Maybe HTML bulletin page itself! Save text if contains 长江 or 大通
                        if "大通" in sub and "宜昌" in sub:
                            html_dst = os.path.join(OUT_DIR, f"{tag}_sediment_{yr}.html")
                            with open(html_dst, "w", encoding="utf-8") as f:
                                f.write(sub)
                            print(f"  [DL-HTML] {yr} -> {html_dst} ({len(sub)} chars)")
                        else:
                            print(f"  [NO-PDF] {yr}: {url}")
                except Exception as e:
                    print(f"  [ERR] {yr}: {e}")


if __name__ == "__main__":
    main()

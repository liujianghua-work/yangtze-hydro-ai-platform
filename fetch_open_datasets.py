# -*- coding: utf-8 -*-
"""
通过 Figshare / Zenodo 公开科研数据 API 检索并下载长江水文官方整编开源数据集
（如 1953-2018 大通年水沙序列、2005-2017 月序列、以及宜昌/汉口/寸滩/沙市多站科研数据集）。
"""

import json
import os
import subprocess
import urllib.parse

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "open_datasets")


def curl_json(url, post_data=None, timeout=25):
    cmd = ["curl.exe", "-sSL", "--max-time", str(timeout), "-A", "YangtzeHydroResearch/1.0"]
    if post_data is not None:
        cmd += ["-X", "POST", "-H", "Content-Type: application/json", "-d", json.dumps(post_data)]
    cmd.append(url)
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"curl failed ({res.returncode}): {res.stderr.decode('utf-8','ignore')}")
    return json.loads(res.stdout.decode("utf-8", "ignore"))


def curl_download(url, dst_path, timeout=60):
    cmd = ["curl.exe", "-sSL", "--max-time", str(timeout), "-A", "YangtzeHydroResearch/1.0", "-o", dst_path, url]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"download failed ({res.returncode}): {res.stderr.decode('utf-8','ignore')}")
    return os.path.getsize(dst_path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Inspect known Figshare articles
    for aid in (9932402, 14151623):
        print(f"\n=== Figshare Article {aid} ===")
        try:
            art = curl_json(f"https://api.figshare.com/v2/articles/{aid}")
            print("Title:", art.get("title"))
            for f in art.get("files", []):
                name = f.get("name")
                sz = f.get("size", 0)
                dl = f.get("download_url")
                print(f"  File: {name} ({sz} bytes) -> {dl}")
                if sz < 25 * 1024 * 1024 and dl:
                    dst = os.path.join(OUT_DIR, f"figshare_{aid}_{name}")
                    if not os.path.exists(dst):
                        got = curl_download(dl, dst)
                        print(f"    [DOWNLOADED] {dst} ({got} bytes)")
        except Exception as e:
            print("  Error:", e)

    # 2. Search Figshare for multi-station Yangtze runoff/sediment/stage datasets
    print("\n=== Searching Figshare for Yangtze multi-station hydrology datasets ===")
    for q in [
        "Yangtze Yichang Hankou Datong sediment runoff",
        "Yangtze River discharge water level station",
        "Three Gorges Yichang Shashi Hankou sediment",
    ]:
        try:
            items = curl_json("https://api.figshare.com/v2/articles/search", post_data={"search_for": q, "page_size": 8})
            print(f"Query: {q} -> {len(items)} hits")
            for it in items[:6]:
                print(f"  [{it.get('id')}] {it.get('title')} ({it.get('published_date','')[:10]})")
        except Exception as e:
            print(f"  Search err ({q}):", e)

    # 3. Search Zenodo for Yangtze multi-station hydrology datasets
    print("\n=== Searching Zenodo for Yangtze hydrology datasets ===")
    for q in [
        "Yangtze Datong Yichang sediment",
        "Yangtze River discharge water level",
    ]:
        try:
            url = "https://zenodo.org/api/records?q=" + urllib.parse.quote(q) + "&size=8"
            data = curl_json(url)
            hits = data.get("hits", {}).get("hits", [])
            print(f"Zenodo Query: {q} -> {len(hits)} hits")
            for h in hits[:6]:
                meta = h.get("metadata", {})
                files = [f.get("key") for f in h.get("files", [])]
                print(f"  [{h.get('id')}] {meta.get('title')} | files={files[:4]}")
        except Exception as e:
            print(f"  Zenodo err ({q}):", e)


if __name__ == "__main__":
    main()

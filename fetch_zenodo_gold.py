# -*- coding: utf-8 -*-
"""
下载 Zenodo & Figshare 上公开的、基于长江委/水利部实测资料整编的
长江干流多站逐日/逐年水文水动力与泥沙数据集。
"""

import json
import os
import subprocess
import urllib.parse

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "open_datasets")


def curl_json(url, timeout=25):
    cmd = ["curl.exe", "-sSL", "--max-time", str(timeout), "-A", "YangtzeHydroResearch/1.0", url]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"curl failed ({res.returncode}): {res.stderr.decode('utf-8','ignore')}")
    return json.loads(res.stdout.decode("utf-8", "ignore"))


def curl_download(url, dst_path, timeout=90):
    cmd = ["curl.exe", "-sSL", "--max-time", str(timeout), "-A", "YangtzeHydroResearch/1.0", "-o", dst_path, url]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise RuntimeError(f"dl failed ({res.returncode}): {res.stderr.decode('utf-8','ignore')}")
    return os.path.getsize(dst_path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Zenodo records
    zenodo_targets = [
        (23716449, None),  # Daily Hydrodynamic Data for Five Yangtze River Mainstem Stations
        (22975242, ["Datong_discharge.csv"]),  # Datong 2003-2020
        (22690458, None),  # Centennial-Scale Hydro-geomorphic Dataset for Middle & Lower Yangtze
    ]
    for zid, only_names in zenodo_targets:
        print(f"\n=== Zenodo {zid} ===")
        try:
            rec = curl_json(f"https://zenodo.org/api/records/{zid}")
            print("Title:", rec.get("metadata", {}).get("title"))
            print("Desc:", (rec.get("metadata", {}).get("description") or "")[:300].replace("\n", " "))
            files = rec.get("files", [])
            print(f"Files ({len(files)}):")
            for f in files:
                key = f.get("key")
                sz = f.get("size", 0)
                link = f.get("links", {}).get("self")
                print(f"  - {key} ({sz} bytes)")
                if only_names and key not in only_names:
                    continue
                if sz < 50 * 1024 * 1024 and link:
                    dst = os.path.join(OUT_DIR, f"zenodo_{zid}_{key}")
                    if not os.path.exists(dst) or os.path.getsize(dst) != sz:
                        got = curl_download(link, dst)
                        print(f"    [DOWNLOADED] {dst} ({got} bytes)")
        except Exception as e:
            print("  Err:", e)

    # 2. Figshare records (SWOT-RiverVal Yangtze benchmark + 1950-2013 Runoff & Sediment)
    for aid in (35240083, 3508019):
        print(f"\n=== Figshare {aid} ===")
        try:
            art = curl_json(f"https://api.figshare.com/v2/articles/{aid}")
            print("Title:", art.get("title"))
            for f in art.get("files", []):
                name = f.get("name")
                sz = f.get("size", 0)
                dl = f.get("download_url")
                print(f"  - {name} ({sz} bytes)")
                if sz < 50 * 1024 * 1024 and dl:
                    dst = os.path.join(OUT_DIR, f"figshare_{aid}_{name}")
                    if not os.path.exists(dst) or os.path.getsize(dst) != sz:
                        got = curl_download(dl, dst)
                        print(f"    [DOWNLOADED] {dst} ({got} bytes)")
        except Exception as e:
            print("  Err:", e)

    # 3. Extra Zenodo search for Cuntan / Xiangjiaba / Zhimenda / Shashi / Nanjing
    print("\n=== Extra Zenodo Search ===")
    for q in ["Cuntan Yichang Hankou Datong", "Yangtze sediment bulletin", "Nanjing Yangtze water level discharge"]:
        try:
            data = curl_json("https://zenodo.org/api/records?q=" + urllib.parse.quote(q) + "&size=6")
            for h in data.get("hits", {}).get("hits", []):
                files = [(f.get("key"), f.get("size")) for f in h.get("files", [])][:3]
                print(f"  [{h.get('id')}] {h.get('metadata',{}).get('title')} | {files}")
        except Exception as e:
            print("  Err:", e)


if __name__ == "__main__":
    main()

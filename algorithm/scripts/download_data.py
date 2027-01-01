"""下载并解压 MovieLens 100K 到项目 data/ml-100k/（数据按约定不入库）。

用法（在仓库根目录）：
    python algorithm/scripts/download_data.py
    python algorithm/scripts/download_data.py --force
"""

from __future__ import annotations

import argparse
import ssl
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_URL = "https://files.grouplens.org/datasets/movielens/ml-100k.zip"


def _ssl_context(insecure: bool) -> ssl.SSLContext:
    if insecure:
        return ssl._create_unverified_context()
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _download(url: str, destination: Path, insecure: bool) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "movie-recommendation-algorithm/1.0"})
    with urllib.request.urlopen(request, timeout=120, context=_ssl_context(insecure)) as response:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        with open(destination, "wb") as fh:
            while True:
                chunk = response.read(1024 * 256)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
        print(f"已下载 {done / 1024 / 1024:.2f} MiB（声明大小 {total / 1024 / 1024:.2f} MiB）")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="下载 MovieLens 100K")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    data_root: Path = args.data_dir
    target = data_root / "ml-100k"
    if (target / "u.data").exists() and (target / "u.item").exists() and not args.force:
        print(f"数据已存在：{target}（如需重新下载请加 --force）")
        return 0

    data_root.mkdir(parents=True, exist_ok=True)
    archive = data_root / "ml-100k.zip"
    partial = data_root / "ml-100k.zip.part"
    for attempt in range(2):
        try:
            print(f"下载 {args.url} ...")
            _download(args.url, partial, insecure=(attempt == 1))
            break
        except Exception as exc:  # noqa: BLE001 - 网络失败时给出清晰提示
            if attempt == 1:
                print(f"下载失败：{exc}", file=sys.stderr)
                return 1
            print(f"证书校验下载失败（{exc}），改用不校验证书重试一次 ...")

    if not zipfile.is_zipfile(partial):
        print("下载内容不是有效的 zip 文件", file=sys.stderr)
        return 1
    with zipfile.ZipFile(partial) as zf:
        zf.extractall(data_root)
    partial.replace(archive)
    if not (target / "u.data").exists():
        print(f"解压后未找到 {target / 'u.data'}", file=sys.stderr)
        return 1
    print(f"MovieLens 100K 已解压到：{target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

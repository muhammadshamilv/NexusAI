"""Download a few MEVA clips from cameras we have NOT used, for a fresh M1 test set.

  python3 ml/nexus_ml/m1/get_new_clips.py

Saves to ml/data/meva/raw/fresh/ (git-ignored). Uses only Python's standard library.
MEVA video: Kitware, CC BY 4.0. Never commit these files.
"""
import os
import re
import sys
import urllib.parse
import urllib.request

BUCKET = "https://mevadata-public-01.s3.amazonaws.com"
PREFIX = "drops-123-r13/2018-03-11/13/"
CAMERAS = ["school.G419", "school.G420", "bus.G508", "bus.G509"]
OUT = "ml/data/meva/raw/fresh"


def list_keys(prefix):
    url = f"{BUCKET}/?prefix={urllib.parse.quote(prefix)}&max-keys=200"
    xml = urllib.request.urlopen(url, timeout=60).read().decode()
    return re.findall(r"<Key>([^<]+)</Key><LastModified>[^<]*</LastModified><ETag>[^<]*</ETag><Size>(\d+)</Size>", xml)


def main():
    os.makedirs(OUT, exist_ok=True)
    found = [(k, int(s)) for k, s in list_keys(PREFIX) if any(f".{c}." in k for c in CAMERAS)]
    if not found:
        sys.exit("No matching clips found in the listing.")
    for key, size in found:
        dest = os.path.join(OUT, os.path.basename(key))
        if os.path.exists(dest) and os.path.getsize(dest) == size:
            print("already have", os.path.basename(key))
            continue
        print(f"downloading {os.path.basename(key)}  ({size/1e6:.0f} MB) ...", flush=True)
        urllib.request.urlretrieve(f"{BUCKET}/{urllib.parse.quote(key)}", dest)
        if os.path.getsize(dest) != size:
            sys.exit(f"size mismatch for {dest}, run again")
    print("\nDone. Clips in", OUT)
    os.system(f"ls -lh {OUT}")


if __name__ == "__main__":
    main()

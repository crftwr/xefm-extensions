# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow", "pillow-heif"]
# ///
"""Resize and convert images in bulk.

usage: image_resize.py --list PATHS.txt --out DIR (--size WxH | --percent N | --long PX)
                       [--fit inside|fill|stretch] [--enlarge]
                       [--format keep|jpeg|png|webp] [--quality N]
                       [--strip] [--suffix TEXT]
       image_resize.py SOURCE [SOURCE...] --out DIR ...

Each SOURCE is a file or a folder (a folder's images, not recursive). --list
reads more SOURCEs from a file, one path a line. Every image is turned the way
its EXIF orientation says, resized, and written into DIR under its own name
(plus --suffix before the extension). Prints one JSON line a file to stdout
({"src", "out", "from", "to"} or {"src", "skipped"}) and a summary line last.
"""

import argparse
import json
import os
import sys

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass

EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp",
    ".heic", ".heif",
}
FORMATS = {"jpeg": ("JPEG", ".jpg"), "png": ("PNG", ".png"), "webp": ("WEBP", ".webp")}
# Formats Pillow can't write back as they came: written as JPEG instead.
KEEP_AS_JPEG = {".heic", ".heif"}


def collect(sources):
    found, seen = [], set()
    for src in sources:
        if os.path.isdir(src):
            paths = sorted(
                os.path.join(src, n) for n in os.listdir(src)
                if not n.startswith(".") and os.path.splitext(n)[1].lower() in EXTS
            )
        else:
            paths = [src]
        for p in paths:
            key = os.path.realpath(p)
            if key not in seen and os.path.isfile(p):
                seen.add(key)
                found.append(p)
    return found


def target_size(w, h, args):
    if args.percent:
        return max(1, round(w * args.percent / 100)), max(1, round(h * args.percent / 100)), "stretch"
    if args.long:
        scale = args.long / max(w, h)
        return max(1, round(w * scale)), max(1, round(h * scale)), "stretch"
    tw, th = args.size
    if args.fit == "inside":
        scale = min(tw / w, th / h)
        return max(1, round(w * scale)), max(1, round(h * scale)), "stretch"
    return tw, th, args.fit


def resize_one(src, args):
    stem, ext = os.path.splitext(os.path.basename(src))
    ext_l = ext.lower()
    if args.format == "keep":
        if ext_l in KEEP_AS_JPEG:
            fmt, out_ext = FORMATS["jpeg"]
        else:
            fmt, out_ext = None, ext
    else:
        fmt, out_ext = FORMATS[args.format]

    with Image.open(src) as im:
        exif = im.getexif()
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im)
        w, h = im.size
        tw, th, mode = target_size(w, h, args)
        if not args.enlarge and (tw > w or th > h):
            if mode == "fill":
                # Crop to the aspect without enlarging.
                scale = min(w / tw, h / th, 1.0)
                tw, th = max(1, round(tw * scale)), max(1, round(th * scale))
            else:
                tw, th = w, h
        if (tw, th) != (w, h):
            if mode == "fill":
                im = ImageOps.fit(im, (tw, th), Image.LANCZOS)
            else:
                im = im.resize((tw, th), Image.LANCZOS)

        out = os.path.join(args.out, stem + args.suffix + out_ext)
        save_fmt = fmt or Image.registered_extensions().get(ext_l)
        params = {}
        if save_fmt in ("JPEG", "WEBP"):
            params["quality"] = args.quality
            if save_fmt == "JPEG" and im.mode not in ("RGB", "L", "CMYK"):
                im = im.convert("RGB")
        if not args.strip:
            if save_fmt in ("JPEG", "WEBP", "PNG", "TIFF") and len(exif):
                exif.pop(0x0112, None)  # orientation: already applied
                params["exif"] = exif.tobytes()
            if icc:
                params["icc_profile"] = icc
        im.save(out, save_fmt, **params)
        return {"src": src, "out": out, "from": [w, h], "to": list(im.size)}


def parse_size(text):
    w, _, h = text.lower().partition("x")
    return int(w), int(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sources", nargs="*")
    ap.add_argument("--list")
    ap.add_argument("--out", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--size", type=parse_size)
    g.add_argument("--percent", type=float)
    g.add_argument("--long", type=int)
    ap.add_argument("--fit", choices=["inside", "fill", "stretch"], default="inside")
    ap.add_argument("--enlarge", action="store_true")
    ap.add_argument("--format", choices=["keep", *FORMATS], default="keep")
    ap.add_argument("--quality", type=int, default=85)
    ap.add_argument("--strip", action="store_true")
    ap.add_argument("--suffix", default="")
    args = ap.parse_args()

    sources = list(args.sources)
    if args.list:
        with open(args.list, encoding="utf-8") as f:
            sources += [line.rstrip("\n") for line in f if line.strip()]
    paths = collect(sources)
    os.makedirs(args.out, exist_ok=True)

    done = skipped = 0
    for p in paths:
        try:
            print(json.dumps(resize_one(p, args), ensure_ascii=False), flush=True)
            done += 1
        except Exception as e:
            print(json.dumps({"src": p, "skipped": str(e)}, ensure_ascii=False), flush=True)
            skipped += 1
    print(json.dumps({"done": done, "skipped": skipped, "out": args.out}))
    sys.exit(0 if done else 2)


if __name__ == "__main__":
    main()

---
name: image-resize
description: Resize or convert the images selected in XeFM's active pane (or the image under the cursor) in bulk - to a preset or custom size, a percentage or a longest side, optionally to JPEG/PNG/WebP with a quality and with metadata stripped - and put the results into the other pane's folder (or beside the originals, a subfolder, or in place of them). Use when the user asks to shrink, resize, scale down or convert images or photos here ("make these smaller", "resize to 1920 wide", "convert to WebP", "画像を縮小", "リサイズして").
---

# Resize and convert images in bulk

Resize or convert the images selected in XeFM's active pane (or the image
under the cursor), and save the results through XeFM's copy. The results go to
the **other pane's folder** unless the user says otherwise.

Run the `xefmctl` commands below as the `xefm` skill says (with XeFM's
`xefmctl_read` / `xefmctl` tools where the session has them).

## 1. Find the images and the destination

- The selection: `xefmctl pane selected`. If nothing is selected, the one item
  from `xefmctl pane focused`. A selected folder stands for the images directly
  inside it (not recursive).
- The source folder: `xefmctl pane path`.
- The default destination: `xefmctl pane path --pane other`.
- All of them must be local paths (for `ssh://` and the like, see **Notes**).

## 2. Decide the settings

Take them from what the user said, and leave everything else at its default:
don't ask about it. If the user gave no size at all, ask once:
`xefmctl choose "Small 854x480" "Medium 1366x768" "Large 1920x1080" "Phone 320x568" "50%"`.

| Setting | Argument | Default |
|---|---|---|
| A box to fit | `--size 1920x1080` | - |
| A percentage | `--percent 50` | - |
| The longest side | `--long 1600` | - |
| How to fit the box | `--fit inside` (keep the aspect) / `fill` (fill and crop) / `stretch` | `inside` |
| Enlarge smaller images too | `--enlarge` | never enlarge |
| Format | `--format keep\|jpeg\|png\|webp` | `keep` (HEIC becomes JPEG) |
| Quality (JPEG, WebP) | `--quality 85` | 85 |
| Strip metadata (location, camera) | `--strip` | keep it |
| Text added to each name | `--suffix " (Medium)"` | depends on the destination |

The EXIF orientation is always applied to the pixels.

Destination and names:

- **The other pane** (the default): the original names. If the other pane
  shows the source folder, treat it as "beside the originals".
- **Beside the originals**: add `--suffix " (<preset name, or 1920x1080 etc.>)"`.
- **A subfolder**: `resized` under the source folder, or the name the user
  gives. Use `--out "$tmp/resized"` in step 3 and copy that folder into the
  source folder.
- **Replacing the originals**: only when the user asks for it plainly. See step 4.

## 3. Make the images in a temporary folder

```sh
tmp=$(mktemp -d)
mkdir "$tmp/out"
# write the image paths to "$tmp/paths.txt", one a line (with the Write tool)
uv run --quiet <this skill's folder>/scripts/image_resize.py --list "$tmp/paths.txt" --out "$tmp/out" <arguments>
```

- `uv` provides Pillow (and pillow-heif for HEIC). Without `uv`, tell the user
  and stop: don't pip-install into the system Python.
- Standard output has one JSON line a file (`from` / `to` are width and
  height; an unreadable file has `skipped`), then a last line
  `{"done", "skipped", "out"}`. If `done` is 0 (exit status 2), say there were
  no images and stop.
- Many images take a while: give the shell command a long timeout (600000 ms).

## 4. Save through XeFM's copy

- Usually: `xefmctl copy <each file in $tmp/out> --to <destination> --wait`.
  If a name is taken, XeFM's conflict dialog asks the user.
- Replacing the originals: first `xefmctl trash <each original> --wait`, then
  copy into the source folder. When the format changes, the extension changes
  too, so say beforehand that the new files will sit under different names.
- If the user declines, tell them the temporary folder's path and stop.

## 5. Report

One line in the chat, for example: "Fitted 12 images into 1920x1080 and saved
them to the right pane (2 were already smaller and kept their size)." Add the
count and names of any files that could not be read.

## Notes

- The script can't read images that are not on the local disk (`ssh://`,
  `s3://`, inside an archive). `xefmctl fetch` can gather them into the
  temporary folder first and the same steps then work, but it is slow: ask the
  user first. A destination that is not local is fine for `copy`.
- If XeFM is suspended (exit status 6), copy is not possible. Tell the user the
  temporary folder's path and to copy from there once back in XeFM.

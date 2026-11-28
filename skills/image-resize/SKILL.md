---
name: image-resize
description: Resize or convert the images selected in XeFM's active pane (or the image under the cursor) in bulk - to a preset or custom size, a percentage or a longest side, optionally to JPEG/PNG/WebP with a quality and with metadata stripped - and save the results beside the originals under new names or into the other pane's folder, asking which (or a subfolder, or in place of the originals). Use when the user asks to shrink, resize, scale down or convert images or photos here ("make these smaller", "resize to 1920 wide", "convert to WebP", "画像を縮小", "リサイズして").
---

# Resize and convert images in bulk

Resize or convert the images selected in XeFM's active pane (or the image
under the cursor), and save the results through XeFM's copy, beside the
originals under new names or in the other pane's folder, as the user picks.

Run the `xefmctl` commands below as the `xefm` skill says (with XeFM's
`xefmctl_read` / `xefmctl` tools where the session has them).

## 1. Find the images and the destination

- The selection: `xefmctl pane selected`. If nothing is selected, the one item
  from `xefmctl pane focused`. A selected folder stands for the images directly
  inside it (not recursive).
- The source folder: `xefmctl pane path`.
- The other pane's folder: `xefmctl pane path --pane other`.
- All of them must be local paths (for `ssh://` and the like, see **Notes**).

## 2. Decide the settings

Take them from what the user said, and leave everything else at its default:
don't ask about it. If the user gave no size at all, ask once:
`xefmctl choose "Resize to" "Small 854x480" "Medium 1366x768" "Large 1920x1080" "Phone 320x568" "50%"`.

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

## 3. Ask where the results go

Unless the user already said, ask once:
`xefmctl choose "Save the resized images" "Beside the originals, under new names" "In the other pane (<its folder>), same names"`.
Exit status 1 (cancelled) means stop. If the other pane shows the source
folder, or is not a folder you can copy into, don't ask: save beside the
originals.

- **Beside the originals**: into the source folder, with
  `--suffix " (<preset name, or 1920x1080, 50% etc.>)"` so no original is hit.
  The user can name the suffix.
- **The other pane**: the original names, no suffix unless the user asks.

Two more, only when the user asks for them in words (they are not in the
question):

- **A subfolder**: `resized` under the source folder, or the name the user
  gives. Use `--out "$tmp/resized"` in step 4 and copy that folder into the
  source folder.
- **Replacing the originals**: see step 5.

## 4. Make the images in a temporary folder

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

## 5. Save through XeFM's copy

- Usually: `xefmctl copy <each file in $tmp/out> --to <the folder from step 3> --wait`.
  If a name is taken, XeFM's conflict dialog asks the user.
- Replacing the originals: first `xefmctl trash <each original> --wait`, then
  copy into the source folder. When the format changes, the extension changes
  too, so say beforehand that the new files will sit under different names.
- If the user declines, tell them the temporary folder's path and stop.

## 6. Report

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

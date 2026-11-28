# xefm-extensions

Extension packages for the [XeFM](https://github.com/crftwr/xefm) file
manager. Each folder is one package with its own `xefm-extension.toml`.

| Package | What it does |
|---|---|
| [classic-blue](classic-blue/) | A blue-background theme in the classic dual-pane look |
| [compute-hash](compute-hash/) | MD5 / SHA-1 / SHA-256 / SHA-512 / BLAKE2b digests of the selected files |
| [git](git/) | Git status before each name, the changed files as one list, any revision as a read-only folder, diffs against it |
| [images-to-pdf](images-to-pdf/) | Combine the selected images into one PDF |
| [lan-share](lan-share/) | Share files on the local network, or receive them from a phone: a link and a QR code, opened in any browser |
| [line-count](line-count/) | Lines, words and characters of the selected files and folders |
| [media-info](media-info/) | Photo EXIF, audio tags and video streams in File Details, as columns and to sort by |
| [os-preview](os-preview/) | Show the selected files in Quick Look: play audio and video, view Office documents (macOS; Windows coming soon) |
| [s3-share](s3-share/) | Copy a time-limited HTTPS link (presigned URL) to an S3 object |
| [size-date-filters](size-date-filters/) | Pane filters for large files and recently modified files |
| [unblock-files](unblock-files/) | Remove the Mark of the Web from downloaded files (Windows) |

## Installing a package

Every package needs XeFM 1.10.0 or later. The desktop app and the terminal app
share `~/.xefm`. A package installed either way is available in both.

### Inside XeFM

In the desktop app or the terminal app, choose **Tools ▸ Advanced ▸ Install
Extension…** and paste the package's source:

```text
github:crftwr/xefm-extensions/<package>
```

XeFM downloads and checks the package and lists everything it adds. Choose
**Install** (the dialog starts on Cancel). XeFM reloads its configuration and
the package is ready. For a released version, add its tag:
`github:crftwr/xefm-extensions/<package>@<package>-v<version>`.

### With the `xefm` command

This works when XeFM was installed with pip, pipx, uv or the Homebrew formula
(`brew install crftwr/tap/xefm`), which put `xefm` on your PATH:

```bash
xefm ext install github:crftwr/xefm-extensions/<package>
```

Then run **Tools ▸ Reload Configuration** in XeFM, or restart it.

### From a downloaded zip

Each release on the [Releases](https://github.com/crftwr/xefm-extensions/releases)
page has the package as a zip, named after its tag
(`compute-hash-v0.2.0.zip`). Download it and give its path to **Install
Extension…** or to `xefm ext install ~/Downloads/compute-hash-v0.2.0.zip`.
The installed copy still knows where newer versions are published.

**Tools ▸ Advanced ▸ Extensions…** shows which packages loaded, and why any
did not. Extensions run inside XeFM with your permissions, so install only
packages you trust.

## Skills for XeFM's AI agents

[skills/](skills/) holds skills for the AI agent in an XeFM session, not
extension packages. Copy a skill's folder into `~/.xefm/skills/` and the next
agent session XeFM starts has it, also as the file-list action
`skill:<name>` (XeFM 1.18.0). See
[AI skills](https://github.com/crftwr/xefm/wiki/AI-skills) on the XeFM wiki
for how to install one.

| Skill | What it does |
|---|---|
| [image-resize](skills/image-resize/) | Resize or convert the selected images in bulk: presets, custom size, percentage or longest side; JPEG/PNG/WebP; saved beside the originals under new names or into the other pane, as you pick |

## Releases

A release is a tag named `<id>-v<version>` (for example
`compute-hash-v0.1.0`). Each package's manifest names this repository in
`updates`, so an installed copy knows where its next version is. Pushing the
tag publishes a GitHub Release with the package attached as `<tag>.zip`
(`.github/workflows/release.yml`).

## Writing a package

See [CLAUDE.md](CLAUDE.md). The XeFM skill for writing extensions is in
[.claude/skills/xefm/](.claude/skills/xefm/).

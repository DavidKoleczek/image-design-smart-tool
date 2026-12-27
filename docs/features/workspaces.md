# Workspaces

Every capability that reads, creates, or organizes images operates in a workspace: the top-level directory of a user's project.

## Directory layout

Image Design keeps all project images in `.image-design/` at the workspace root, and keeps tool metadata and state in `.image-design/.agents/`:

```text
<workspace>/
  .image-design/
    logo.svg
    concepts/
      cactus.png
    .agents/
      .gitignore
      app/
      elevenlabs/
      images/<id>/
        image.json
        image.py
        image.py.lock
        versions/
        runs/
        work/
        sessions/
      locks/
```

- Passing a path to `.image-design` itself resolves to its parent workspace.
- When `workspace` is omitted, CLI commands and library functions default to the current working directory. The browser app defaults to the last opened workspace that still exists.
- A workspace path that is not a directory fails with reason `no-such-workspace`.
- A workspace with no `.image-design/` directory yet lists as empty. Opening or listing a workspace writes nothing in it.
- `.agents/` is created the first time the tool writes metadata or state. Its `.gitignore` ignores everything inside `.agents/` except each image's `image.json`, `image.py`, and `image.py.lock`, so image records and SVG source scripts can be committed with the project while versions, runs, and app state stay local.
- `design-image` agents run with the workspace as their working directory so they can read the rest of the project and run `image-design` commands targeting the same images.

See [Storage](../06-storage.md) for every file stored inside `.agents/` and in user config and state directories.

## Image names and formats

An image is identified by its path inside `.image-design/` using forward slashes, such as `concepts/cactus.png`.

- Supported workspace extensions: `.png`, `.jpg`, `.webp`, `.gif`, and `.svg`.
- Paths cannot be absolute, escape `.image-design/` with `..`, point inside `.agents/`, contain hidden path components starting with `.`, or end any component with a dot or space (which Windows strips). Invalid paths fail with reason `invalid-name`.
- Hidden files and folders (names starting with `.`) are excluded from listings.
- Name lookup is case-insensitive (matching Windows and macOS behavior); results return the recorded casing.

## Hand-placed files and manual edits

- Image files placed directly into `.image-design/` outside the tool are listed like any other, with `id=None` and no versions until the tool first operates on them, at which point the existing file is saved as `v1`.
- If a tracked image's file is edited externally outside the tool, the next edit or version restore automatically saves those hand changes as their own version before overwriting the file.
- If a tracked image's file is moved or renamed outside the tool, run [`relink-images`](image-management.md#relinking-moved-files) (or open the app, which relinks automatically).

## Concurrency and locks

- Only one non-draft generation or SVG drawing run can work on an image at a time, enforced across processes via lock files in `.agents/locks/`. A conflicting request fails with reason `already-running`.
- Only one `design-image` agent can work on an image at a time; each call it makes acquires the image lock only while that call runs.
- Draft runs (`--draft`) do not lock the image and can run concurrently with each other and with a non-draft run.
- Locks left behind by processes that terminated unexpectedly are detected and reclaimed automatically.

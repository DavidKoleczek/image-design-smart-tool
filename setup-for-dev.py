"""
Cross-platform script to set up a development environment for the project.
It assumes that you have installed all the prerequisites listed in CONTRIBUTING.md.

Commands:
    uv run setup-for-dev.py                  Install every dependency and the precommit hooks, and update `reference/`.
    uv run setup-for-dev.py --no-website     Skip the website worktree and its dependencies.
    uv run setup-for-dev.py --update         Only update `reference/`, both its repositories and its documentation.
    uv run setup-for-dev.py --update repos   Only update the repositories.
    uv run setup-for-dev.py --update docs    Only download the documentation again, which takes a few minutes.
"""

import argparse
import concurrent.futures
import datetime
import http.client
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import time
import tomllib
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[0]
REFERENCE_ROOT = REPO_ROOT / "reference"
WEBSITE_WORKTREE = REPO_ROOT / "site"
REFERENCES = [
    "https://github.com/microsoft/amplifier-smart-tools",
    "https://github.com/openai/codex",
    "https://github.com/anthropics/claude-agent-sdk-python",
    "https://github.com/agentskills/agentskills",
    "https://github.com/modelcontextprotocol/python-sdk",
    "https://github.com/modelcontextprotocol/ext-apps",
    "https://github.com/microsoft/amplifier-smart-tool-creator",
    "https://github.com/microsoft/amplifier-smart-tool-reality-check",
    "https://github.com/DavidKoleczek/3d-modeling-smart-tool",
    "https://github.com/astral-sh/uv",
    "https://github.com/DavidKoleczek/my-design-systems",
    "https://github.com/openai/openai-python",
    "https://github.com/DavidKoleczek/reference-store",
    "https://github.com/vercel-labs/skills",
]
# Kept in a folder of their own, since `skills` is also the name of another reference.
ELEVENLABS_ROOT = REFERENCE_ROOT / "elevenlabs"
ELEVENLABS_REFERENCES = ["https://github.com/elevenlabs/plugin", "https://github.com/elevenlabs/skills"]
ELEVENLABS_DOCS = ELEVENLABS_ROOT / "docs"
ELEVENLABS_DOCS_URL = "https://elevenlabs.io/docs/"
ELEVENLABS_DOCS_INDEX = ELEVENLABS_DOCS_URL + "llms.txt"
# Every `llms.txt` index links the Markdown pages of its section and the indexes of its subsections. Path segments are
# limited to the characters the site uses, so no link can name a file outside the mirror.
ELEVENLABS_DOCS_LINK = re.compile(r"\((https://elevenlabs\.io/docs/(?:[\w-]+/)*(?:[\w.-]+\.md|llms\.txt))\)")
DOCS_WORKERS = 8
WINDOWS_LOCK = Path(__file__).parent / "windows" / "Cargo.lock"
# Crates the Windows app is built on. Each is cloned at the version `windows/Cargo.lock` has
CRATE_REFERENCES = {
    "tao": "https://github.com/tauri-apps/tao",
    "tray-icon": "https://github.com/tauri-apps/tray-icon",
    "wry": "https://github.com/tauri-apps/wry",
}
# How these repositories tag a release.
CRATE_TAG = "{crate}-v{version}"
# A tag is checked out with no branch, which git otherwise explains at length.
QUIET_GIT = ["git", "-c", "advice.detachedHead=false"]


def run(command: str) -> None:
    """Run a command, forwarding its output to this process's stdout and stderr."""
    subprocess.run(shlex.split(command), check=True)


def clone_or_update_references(repositories: list[str], root: Path) -> None:
    """Clone each repository that is absent from `root`, and move each present one to its branch's latest commit."""
    for repository in repositories:
        destination = root / repository.rsplit("/", 1)[-1]
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["git", "clone", "--depth", "1", "--single-branch", repository, str(destination)], check=True
            )
            continue
        subprocess.run(["git", "-C", str(destination), "fetch", "--depth", "1"], check=True)
        # A shallow fetch leaves nothing to fast-forward from, so the clone is moved instead. `--keep` keeps any
        # local edits, and stops rather than overwrite one.
        subprocess.run(["git", "-C", str(destination), "reset", "--keep", "FETCH_HEAD"], check=True)


def clone_crate_references() -> None:
    """Clone each crate reference at its locked version, and move a clone left at another version to it."""
    lock = tomllib.loads(WINDOWS_LOCK.read_text(encoding="utf-8"))
    versions = {package["name"]: package["version"] for package in lock["package"]}
    for crate, repository in CRATE_REFERENCES.items():
        version = versions.get(crate)
        if version is None:
            print(f"{crate} is not in {WINDOWS_LOCK.name}; skipping its reference.")
            continue
        destination = REFERENCE_ROOT / crate
        tag = CRATE_TAG.format(crate=crate, version=version)
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [*QUIET_GIT, "clone", "--depth", "1", "--single-branch", "--branch", tag, repository, str(destination)],
                check=True,
            )
            continue
        git = [*QUIET_GIT, "-C", str(destination)]
        # The tag is missing from a clone of the default branch, or of another release.
        tagged = subprocess.run([*git, "rev-parse", "--verify", "--quiet", f"{tag}^{{commit}}"], capture_output=True)
        head = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, check=True)
        if tagged.returncode != 0 or tagged.stdout != head.stdout:
            subprocess.run([*git, "fetch", "--depth", "1", "origin", "tag", tag], check=True)
            subprocess.run([*git, "checkout", tag], check=True)


def update_repositories() -> None:
    clone_or_update_references(REFERENCES, REFERENCE_ROOT)
    clone_or_update_references(ELEVENLABS_REFERENCES, ELEVENLABS_ROOT)
    clone_crate_references()


def update_elevenlabs_docs(refresh: bool) -> None:
    """Mirror ElevenLabs' documentation when its top index is absent, or on `refresh`.

    Nothing is written until every file is in, and the top index is written last, so an interrupted run starts over on
    the next.
    """
    if (ELEVENLABS_DOCS / "llms.txt").exists() and not refresh:
        print("Keeping the downloaded ElevenLabs documentation; `--update docs` downloads it again.")
        return
    print("Downloading the ElevenLabs documentation, which takes a few minutes.", flush=True)
    files = crawl_elevenlabs_docs()
    index = files.pop(ELEVENLABS_DOCS_INDEX)
    if index is None:
        raise RuntimeError(
            f"ElevenLabs refused {ELEVENLABS_DOCS_INDEX}. Check that it still exists, and update "
            "ELEVENLABS_DOCS_INDEX if it moved."
        )
    served = {url: body for url, body in files.items() if body is not None}
    if ELEVENLABS_DOCS.exists():
        shutil.rmtree(ELEVENLABS_DOCS)
    for url, body in [*served.items(), (ELEVENLABS_DOCS_INDEX, index)]:
        path = ELEVENLABS_DOCS / url.removeprefix(ELEVENLABS_DOCS_URL)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    print(f"Downloaded {len(served) + 1:,} files. {len(files) - len(served):,} more are listed but not served.")


def crawl_elevenlabs_docs() -> dict[str, bytes | None]:
    """Download every file the `llms.txt` indexes lead to from the top one, by URL. One the site refuses is None."""
    files: dict[str, bytes | None] = {}
    pending = [ELEVENLABS_DOCS_INDEX]
    with concurrent.futures.ThreadPoolExecutor(max_workers=DOCS_WORKERS) as pool:
        while pending:
            links: list[str] = []
            for url, body in zip(pending, pool.map(download, pending), strict=True):
                files[url] = body
                if body is not None and url.endswith("llms.txt"):
                    links += ELEVENLABS_DOCS_LINK.findall(body.decode())
            pending = [link for link in dict.fromkeys(links) if link not in files]
            print(f"{len(files):,} files downloaded, {len(pending):,} more found.", flush=True)
    return files


def download(url: str) -> bytes | None:
    """Get a URL, or None when the site refuses it. Anything else that fails is tried twice more."""
    request = urllib.request.Request(url, headers={"User-Agent": "setup-for-dev"})
    error: Exception | None = None
    for delay in (0, 2, 5):
        time.sleep(delay)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as caught:
            # ElevenLabs answers 403, not 404, for a page it does not have.
            if caught.code in (403, 404):
                return None
            error = caught
        except (OSError, http.client.HTTPException) as caught:
            error = caught
    raise RuntimeError(f"Downloading {url} failed: {error}. Check the connection and run this script again.") from error


def write_elevenlabs_readme() -> None:
    """Describe the ElevenLabs clones and documentation as they are now, once all of them are present."""
    index = ELEVENLABS_DOCS / "llms.txt"
    clones = {repository: ELEVENLABS_ROOT / repository.rsplit("/", 1)[-1] for repository in ELEVENLABS_REFERENCES}
    if not all(path.exists() for path in (index, *clones.values())):
        return
    lines = []
    for repository, clone in clones.items():
        head = subprocess.run(
            ["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, check=True, text=True
        ).stdout.strip()
        lines.append(f"- [{clone.name}]({clone.name}/) is {repository} at [{head[:7]}]({repository}/commit/{head}).")
    readme = ELEVENLABS_README.format(
        clones="\n".join(lines),
        index=ELEVENLABS_DOCS_INDEX,
        fetched=datetime.datetime.fromtimestamp(index.stat().st_mtime, datetime.UTC),
        indexes=len(list(ELEVENLABS_DOCS.rglob("llms.txt"))),
        pages=len(list(ELEVENLABS_DOCS.rglob("*.md"))),
    )
    (ELEVENLABS_ROOT / "README.md").write_text(readme, encoding="utf-8", newline="\n")


def install_app_dependencies() -> None:
    """Only when pnpm is present; the compiled app is committed, so Node is needed only to change it."""
    pnpm = shutil.which("pnpm")
    if pnpm is None:
        print("pnpm not found; skipping the app's dependencies. Install Node 22+ and pnpm to change the frontend.")
        return
    subprocess.run([pnpm, "--dir", "app", "install", "--frozen-lockfile"], check=True)


def fetch_windows_crates() -> None:
    """Only when cargo is present; Rust is needed only to change the Windows app."""
    cargo = shutil.which("cargo")
    if cargo is None:
        print("cargo not found; skipping the Windows app's crates. Install Rust to change the Windows app.")
        return
    subprocess.run([cargo, "fetch", "--locked"], cwd=WINDOWS_LOCK.parent, check=True)


def setup_website_worktree() -> None:
    """Mount the website branch once. The evaluations can run without a website or Node."""
    site = WEBSITE_WORKTREE
    git = ["git", "-C", str(REPO_ROOT)]
    if not site.exists():
        branch = subprocess.run([*git, "show-ref", "--verify", "--quiet", "refs/heads/website"])
        if branch.returncode != 0:
            fetched = subprocess.run([*git, "fetch", "origin", "website:website"])
            if fetched.returncode != 0:
                print("Could not fetch the website branch. Skipping the site/ worktree.")
                return
        subprocess.run([*git, "worktree", "add", str(site), "website"], check=True)
    elif not (site / ".git").is_file():
        print("site/ already exists and is not a linked worktree. Leaving it alone.")
        return

    website = site / "website"
    if (website / "package.json").is_file():
        pnpm = shutil.which("pnpm")
        if pnpm is None:
            print("pnpm not found. Install Node 22+ and pnpm to build the website.")
            return
        subprocess.run([pnpm, "--dir", str(website), "install", "--frozen-lockfile"], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Set up a development environment for the project.")
    parser.add_argument(
        "--update",
        nargs="?",
        choices=["all", "repos", "docs"],
        const="all",
        help="only update reference/: its repositories, its downloaded documentation, or all of it, the default",
    )
    parser.add_argument("--no-website", action="store_true", help="skip the website worktree and its dependencies")
    args = parser.parse_args()
    update = args.update
    if update is None:
        run("uv --version")
        run("prek --version")
        run("uv sync --frozen --all-extras --all-groups")
        run("prek install --allow-missing-config")
    if update != "docs":
        update_repositories()
    if update is None:
        install_app_dependencies()
        fetch_windows_crates()
        if not args.no_website:
            setup_website_worktree()
    if update != "repos":
        update_elevenlabs_docs(refresh=update is not None)
    write_elevenlabs_readme()


# Down here to keep its text out of the way of the code.
ELEVENLABS_README = """# ElevenLabs reference

`uv run setup-for-dev.py` writes this README and keeps this directory current. It updates the clones on every run and downloads the documentation only when `docs/llms.txt` is absent. `uv run setup-for-dev.py --update docs` downloads a fresh copy.

## Start here

- [ElevenLabs MCP server](docs/eleven-api/resources/mcp-server.md) covers creative tools, credit usage and generated file links.
- [Hosted MCP server](docs/eleven-agents/operate/hosted-mcp.md) covers authentication and permissions.
- [ElevenCreative Flows](docs/eleven-creative/products/flows.md) explains how to combine generation steps.
- [Image and video models](docs/overview/capabilities/image-video.md) lists each model's inputs, sizes and availability by country.
- [Create image](docs/api-reference/flows/image/create.md) lists the values each parameter accepts for the models in the API, which are fewer than the MCP server has.
- [Creative studio skill](plugin/skills/mcp/creative-studio/SKILL.md) covers working with the MCP server's creative tools.

## Source repositories

Both directories are shallow clones of their repository's default branch at depth 1. No plugins or skills are installed.

{clones}

## Documentation

The [local index](docs/llms.txt) came from [ElevenLabs' public documentation index]({index}) on {fetched:%Y-%m-%d at %H:%M} UTC. It includes {indexes:,} indexes and the {pages:,} Markdown pages listed in them.

Paths mirror the source site. To find the original URL of any document, append its path relative to this README to `https://elevenlabs.io/`. For example, the [MCP overview](https://elevenlabs.io/docs/eleven-api/resources/mcp-server.md) is stored at `docs/eleven-api/resources/mcp-server.md`.

The snapshot includes text and Markdown only. Links and media references retain their original targets, so some require the live site.
"""


if __name__ == "__main__":
    main()

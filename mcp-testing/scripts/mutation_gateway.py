"""Test-only real backend mutations; production startup never imports this module."""
from __future__ import annotations

import argparse
from pathlib import Path

from sandbox_kit_clone.vfs.core import VFS

MUTANTS = {"unicode_loss": "roundtrip", "empty_newline": "roundtrip", "shared_workspace": "isolation"}


def install_mutation(name: str):
    """Patch actual storage behavior, not tool outputs or test evidence. Return an undo callback."""
    if name == "shared_workspace":
        original = VFS.__init__

        def shared(self, workspace_db_path, settings):
            return original(self, Path(workspace_db_path).parent / "mutant-shared.sqlite", settings)

        VFS.__init__ = shared
        return lambda: setattr(VFS, "__init__", original)
    if name not in {"unicode_loss", "empty_newline"}:
        raise ValueError("Unknown backend mutant")
    original = VFS.write_file

    def corrupted(self, path, content):
        data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
        if name == "unicode_loss":
            data = data.decode("utf-8").encode("ascii", errors="ignore")
        elif not data:
            data = b"\n"
        return original(self, path, data)

    VFS.write_file = corrupted
    return lambda: setattr(VFS, "write_file", original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mutation", choices=sorted(MUTANTS))
    args = parser.parse_args()
    from sandbox_kit_clone.config import get_settings
    from sandbox_kit_clone.main import main as serve
    settings = get_settings()
    root = Path(__file__).resolve().parents[2]
    data = Path(settings.data_dir).resolve()
    if settings.host != "127.0.0.1" or settings.provider != "docker" or not any(
        data.is_relative_to(root / name) for name in [".run", "artifacts"]
    ):
        raise RuntimeError("Mutation gateway requires a private loopback Docker deployment under .run/ or artifacts/")
    install_mutation(args.mutation)
    print("TEST-ONLY BACKEND MUTATION: " + args.mutation, flush=True)
    serve()


if __name__ == "__main__":
    main()

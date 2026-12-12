"""Copy toolkit data into the wheel so an installed avpl can find its checkout files."""

from __future__ import annotations

import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

DATA_DIRS = ("schemas", "profiles", "vocab", "lang", "data")


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        src_root = Path(__file__).resolve().parent
        dest_root = Path(self.build_lib) / "avpl" / "toolkit"
        dest_root.mkdir(parents=True, exist_ok=True)
        for name in DATA_DIRS:
            src = src_root / name
            dst = dest_root / name
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        docs_dest = dest_root / "docs"
        docs_dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_root / "docs" / "error-codes.json", docs_dest / "error-codes.json")


setup(cmdclass={"build_py": BuildPy})

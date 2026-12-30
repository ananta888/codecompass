"""Build the optional binding from a local anomalyco/tree-sitter-blood checkout."""

import hashlib
import os
from pathlib import Path

from setuptools import Extension, setup
from setuptools.command.build_ext import build_ext

REVISION = "53868306130cb4039580b2d12bf9d57684f93ab8"
FILES = {
    "parser.c": "c334a62616b50f25513569ee4f4c17a46d62a5b19cec4b4b37934076c1586382",
    "scanner.c": "5a9f8a20f6c41bb36380d03a175ca1c5d92e6e1a74e4da47ddfd1d2a3eb5c054",
    "tree_sitter/parser.h": "11b654fbba7770b1c710cc14b169be2deb5d89c0f87233d4605037c26c1ff657",
}


class GrammarBuild(build_ext):
    def build_extension(self, ext: Extension) -> None:
        source = Path(os.environ["BLOOD_GRAMMAR"]) / "src"
        build = Path(self.build_temp) / "blood"
        for name, digest in FILES.items():
            raw = (source / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise RuntimeError(f"Expected anomalyco/tree-sitter-blood {REVISION} ({name})")
            target = build / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            if name.endswith(".c"):
                ext.sources.append(str(target))
        super().build_extension(ext)


setup(
    name="codecompass-blood-grammar",
    version="0.1.0+" + REVISION[:12],
    license="MIT",
    packages=[],
    cmdclass={"build_ext": GrammarBuild},
    ext_modules=[
        Extension("codecompass_blood_grammar", ["binding.c"], define_macros=[("BLOOD_REVISION", f'"{REVISION}"')])
    ],
)

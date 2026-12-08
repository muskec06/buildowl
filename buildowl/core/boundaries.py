"""Static module-boundary check (PROJECT.md section 4).

- calc imports nothing from the package except calc
- core never imports modules
- modules/<a> imports only core, calc and itself (never modules/<b>)
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Violation:
    file: str
    line: int
    imported: str
    rule: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: imports {self.imported} ({self.rule})"


def _module_name(file: Path, src_root: Path) -> tuple[str, bool]:
    parts = list(file.relative_to(src_root).with_suffix("").parts)
    is_pkg = parts[-1] == "__init__"
    if is_pkg:
        parts = parts[:-1]
    return ".".join(parts), is_pkg


def _imports(tree: ast.AST, module: str, is_pkg: bool) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    base = module.split(".") if is_pkg else module.split(".")[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(node.lineno, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                anchor = base[: len(base) - (node.level - 1)] if node.level > 1 else base
                target = ".".join([*anchor, *([node.module] if node.module else [])])
            else:
                target = node.module or ""
            found.append((node.lineno, target))
            # `from pkg.modules import other` imports a sibling module package
            found += [(node.lineno, f"{target}.{a.name}") for a in node.names if a.name != "*"]
    return found


def _within(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(prefix + ".")


def _rule(module: str, imported: str, package: str) -> str | None:
    calc, core, mods = f"{package}.calc", f"{package}.core", f"{package}.modules"
    if not _within(imported, package) or imported == package:
        return None
    if _within(module, calc) and not _within(imported, calc):
        return "calc is pure: it may import only calc"
    if _within(module, core) and _within(imported, mods):
        return "core must not import modules"
    if _within(module, mods) and module != mods:
        own = ".".join(module.split(".")[:3])
        if imported == mods or _within(imported, own):
            return None
        if not (_within(imported, core) or _within(imported, calc)):
            return "a module may import only core, calc and itself"
    return None


def check(src_root: Path, package: str = "buildowl") -> list[Violation]:
    violations: list[Violation] = []
    for file in sorted((src_root / package).rglob("*.py")):
        module, is_pkg = _module_name(file, src_root)
        tree = ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
        seen: set[tuple[int, str]] = set()
        for line, imported in _imports(tree, module, is_pkg):
            rule = _rule(module, imported, package)
            if rule and (line, imported) not in seen:
                seen.add((line, imported))
                rel = file.relative_to(src_root).as_posix()
                violations.append(Violation(rel, line, imported, rule))
    return violations

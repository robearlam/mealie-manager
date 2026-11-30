"""Layering (ADR-002): ``services/`` and ``domain/`` never import ``mealie_manager.web``."""

import ast
from pathlib import Path

PACKAGE = "mealie_manager"
SRC = Path(__file__).resolve().parents[2] / "src" / PACKAGE
FORBIDDEN = f"{PACKAGE}.web"


def imported_modules(source: str, module: str, *, is_package: bool = False) -> set[str]:
    """Absolute dotted names a module imports, with relative imports resolved."""
    package_parts = module.split(".") if is_package else module.split(".")[:-1]
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package_parts[: len(package_parts) - (node.level - 1)]
                prefix = ".".join(base)
                target = f"{prefix}.{node.module}" if node.module else prefix
            else:
                target = node.module or ""
            found.add(target)
            found.update(f"{target}.{alias.name}" for alias in node.names)
    return found


def violations(source: str, module: str) -> list[str]:
    return sorted(
        name
        for name in imported_modules(source, module)
        if name == FORBIDDEN or name.startswith(FORBIDDEN + ".")
    )


def _module_name(path: Path) -> str:
    relative = path.relative_to(SRC.parent).with_suffix("")
    return ".".join(relative.parts)


def test_services_and_domain_do_not_import_web() -> None:
    files = [
        path for layer in ("services", "domain") for path in sorted((SRC / layer).rglob("*.py"))
    ]
    assert files, "no source files found under services/ or domain/"
    offenders = {
        str(path.relative_to(SRC)): found
        for path in files
        if (found := violations(path.read_text(encoding="utf-8"), _module_name(path)))
    }
    assert offenders == {}


def test_helper_flags_web_imports() -> None:
    source = "import mealie_manager.web.x\nfrom mealie_manager.web import forms\n"
    assert violations(source, "mealie_manager.services.y") == [
        "mealie_manager.web",
        "mealie_manager.web.forms",
        "mealie_manager.web.x",
    ]


def test_helper_resolves_relative_imports() -> None:
    assert violations("from ..web import forms\n", "mealie_manager.services.y") == [
        "mealie_manager.web",
        "mealie_manager.web.forms",
    ]
    assert violations("from . import y\n", "mealie_manager.services.z") == []

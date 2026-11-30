from pathlib import Path

from mealie_manager.clients.llm.anthropic import AnthropicUrlFinder
from mealie_manager.clients.llm.base import RecipeUrlFinder
from tests.unit.test_import_direction import PACKAGE, SRC, imported_modules

LLM_DIR = SRC / "clients" / "llm"
FORBIDDEN = (f"{PACKAGE}.services", f"{PACKAGE}.web")


def _module_name(path: Path) -> str:
    return ".".join(path.relative_to(SRC.parent).with_suffix("").parts)


def test_llm_clients_do_not_import_services_or_web() -> None:
    files = sorted(LLM_DIR.glob("*.py"))
    assert {path.name for path in files} >= {"base.py", "anthropic.py", "registry.py"}
    offenders = {
        path.name: sorted(
            name
            for name in imported_modules(
                path.read_text(encoding="utf-8"),
                _module_name(path),
                is_package=path.name == "__init__.py",
            )
            if any(name == bad or name.startswith(bad + ".") for bad in FORBIDDEN)
        )
        for path in files
    }
    assert {name: found for name, found in offenders.items() if found} == {}


def test_anthropic_finder_satisfies_protocol() -> None:
    finder: RecipeUrlFinder = AnthropicUrlFinder("sk-ant-test", "m")  # checked by mypy
    assert finder is not None

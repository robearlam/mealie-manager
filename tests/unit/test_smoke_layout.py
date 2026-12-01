"""Keep the smoke module's import and marker rules true (T020)."""

import ast
from pathlib import Path

SMOKE_FILE = Path(__file__).parents[1] / "smoke" / "test_llm_providers.py"
ALLOWED_IMPORTS = {
    "os",
    "pytest",
    "mealie_manager.clients.llm.base",
    "mealie_manager.clients.llm.registry",
    "mealie_manager.config",
    "mealie_manager.domain.models",
}


def _tree() -> ast.Module:
    return ast.parse(SMOKE_FILE.read_text())


def test_smoke_module_imports_only_the_allow_list() -> None:
    modules: set[str] = set()
    for node in ast.walk(_tree()):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    assert modules <= ALLOWED_IMPORTS


def test_smoke_module_has_three_marked_provider_tests() -> None:
    tree = _tree()
    names = [
        n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
    ]
    assert len(names) == 3
    assert {p for p in ("anthropic", "openai", "gemini") if any(p in n for n in names)} == {
        "anthropic",
        "openai",
        "gemini",
    }
    source = SMOKE_FILE.read_text()
    assert "pytestmark = pytest.mark.smoke" in source
    for variable in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        assert f'"{variable}"' in source

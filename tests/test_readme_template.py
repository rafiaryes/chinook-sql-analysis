from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_readme_template_placeholders_and_setup() -> None:
    content = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for required in [
        "Chinook SQL",
        "DuckDB",
        "python -m venv .venv",
        "pip install -r requirements.txt",
        "scripts.prepare_db",
        "[Fill after completing analysis]",
    ]:
        assert required in content

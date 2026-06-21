"""Export the FastAPI OpenAPI schema to docs/openapi.yaml."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.main import app


def main() -> None:
    spec = app.openapi()
    docs_dir = Path(__file__).resolve().parents[1] / "docs"
    docs_dir.mkdir(exist_ok=True)
    output = docs_dir / "openapi.yaml"
    output.write_text(
        yaml.safe_dump(spec, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    print(f"Exported OpenAPI spec to {output}")


if __name__ == "__main__":
    main()

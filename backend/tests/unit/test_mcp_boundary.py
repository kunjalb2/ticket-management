"""One-way dependency boundary (feature 017, research D8).

`mcp_server → app` is the only allowed import direction: nothing under
`app/` may ever import `mcp_server`. Guards the empty set now and forever
— if the HTTP app ever grows a reverse import, this fails immediately.
"""

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_app_never_imports_mcp_server() -> None:
    app_dir = BACKEND_DIR / "app"
    assert app_dir.is_dir()
    offenders: list[str] = []
    for path in app_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if (
                "mcp_server" in line
                and ("import" in line or "from" in line)
            ):
                offenders.append(f"{path.relative_to(BACKEND_DIR)}:{lineno}: {stripped}")
    assert offenders == [], (
        "app/ must never import mcp_server (one-way dependency): "
        + "\n".join(offenders)
    )

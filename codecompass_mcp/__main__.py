"""Module entry point: ``python3 -m codecompass_mcp``."""

from .server import serve_stdio

if __name__ == "__main__":
    raise SystemExit(serve_stdio())

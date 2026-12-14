"""CodeCompass MCP adapter package.

Exposes the vertical-slice tools (index, query, node, architecture) as Model
Context Protocol tools over stdio JSON-RPC 2.0. The package is a pure adapter:
all domain logic stays in ``codecompass_slice`` and the graph kernel.
"""

from .server import SERVER_INFO, CodeCompassMcpServer, serve_stdio

__all__ = ["SERVER_INFO", "CodeCompassMcpServer", "serve_stdio"]

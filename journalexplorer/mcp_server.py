"""
Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 stdio server
for JournalExplorer.

Launch:
    python3 -m journalexplorer.cli mcp

Compatible with Claude Desktop, Cursor, GitHub Copilot, Antigravity, and any
MCP-compliant AI host.
"""
import json
import sys
from pathlib import Path

from . import __version__
from .diagnostics import get_capabilities, inspect_archive, validate_target
from .pipeline import generate_explorer

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "journalexplorer_capabilities",
        "description": "Return a self-describing JSON manifest of JournalExplorer capabilities, supported metadata formats (.csv, .bib, .json), preset themes, optional packages (pypdf, networkx), and config schema.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "journalexplorer_validate",
        "description": "Pre-flight validate a journal metadata file (.csv, .bib, .json) or journal_config.json before building. Detects missing files, empty titles/years/authors, duplicate IDs, and reports diagnostics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute or relative path to a metadata file (.csv, .bib, .json) or journal_config.json.",
                }
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "journalexplorer_inspect",
        "description": "Token-efficient summary of a journal archive without writing output files: counts works, year span, languages, disciplines, co-authorships, and top-N authors/keywords.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to a metadata file (.csv, .bib, .json) or journal_config.json.",
                },
                "top": {
                    "type": "integer",
                    "description": "Maximum number of top authors and keywords to return (default: 10).",
                    "default": 10,
                },
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "journalexplorer_build",
        "description": "Build a complete 100% static JournalExplorer web application from a journal_config.json file (or inline config parameters) into an output directory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "config_path": {
                    "type": "string",
                    "description": "Path to journal_config.json. Relative paths inside the config are resolved against its directory.",
                },
                "output_dir": {
                    "type": "string",
                    "description": "Destination directory for the generated static web app (e.g., dist_sample).",
                },
            },
            "required": ["config_path", "output_dir"],
            "additionalProperties": False,
        },
    },
]


def _send(obj: dict):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _handle_tool_call(name: str, args: dict) -> dict:
    if name == "journalexplorer_capabilities":
        res = get_capabilities()
    elif name == "journalexplorer_validate":
        res = validate_target(Path(args["path"]))
    elif name == "journalexplorer_inspect":
        res = inspect_archive(Path(args["path"]), top_n=int(args.get("top", 10)))
    elif name == "journalexplorer_build":
        cfg_path = Path(args["config_path"]).expanduser().resolve()
        if not cfg_path.is_file():
            raise FileNotFoundError(f"Config file not found: {cfg_path}")
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        for key in ("metadata_path", "pdf_root", "taxonomy", "author_aliases"):
            if cfg.get(key) and isinstance(cfg[key], str) and not Path(cfg[key]).is_absolute():
                cfg[key] = str((cfg_path.parent / cfg[key]).resolve())
        logs = []
        summary = generate_explorer(cfg, Path(args["output_dir"]).expanduser().resolve(), progress_cb=logs.append)
        res = {"status": "ok", "summary": summary, "logs": logs}
    else:
        raise ValueError(f"Unknown tool: {name}")

    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(res, ensure_ascii=False, indent=2),
            }
        ],
        "isError": False,
    }


def serve_stdio():
    """Run the JSON-RPC 2.0 MCP server over stdin/stdout."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req_id = None
        try:
            msg = json.loads(line)
            req_id = msg.get("id")
            method = msg.get("method")
            params = msg.get("params") or {}

            if method == "initialize":
                _send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": PROTOCOL_VERSION,
                        "capabilities": {"tools": {}},
                        "serverInfo": {
                            "name": "journalexplorer",
                            "version": __version__,
                        },
                    },
                })
            elif method == "notifications/initialized":
                continue
            elif method == "ping":
                _send({"jsonrpc": "2.0", "id": req_id, "result": {}})
            elif method == "tools/list":
                _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
            elif method == "tools/call":
                tname = params.get("name", "")
                targs = params.get("arguments") or {}
                try:
                    result = _handle_tool_call(tname, targs)
                    _send({"jsonrpc": "2.0", "id": req_id, "result": result})
                except Exception as exc:
                    _send({
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                            "isError": True,
                        },
                    })
            elif req_id is not None:
                _send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                })
        except Exception as exc:
            if req_id is not None:
                _send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32700, "message": f"Parse/internal error: {exc}"},
                })

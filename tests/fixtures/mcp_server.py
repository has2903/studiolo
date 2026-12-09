"""Server MCP minimo per le prove (stdio): uno strumento di sola lettura e uno che scrive in un file."""
import json
import sys

TOOLS = [
    {"name": "somma", "description": "Somma due numeri", "annotations": {"readOnlyHint": True},
     "inputSchema": {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}},
    {"name": "annota", "description": "Scrive una nota nel file delle note",
     "inputSchema": {"type": "object", "properties": {"testo": {"type": "string"}}, "required": ["testo"]}},
]
print("server di prova avviato", file=sys.stderr, flush=True)
for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    m, p = msg["method"], msg.get("params") or {}
    if m == "initialize":
        res = {"protocolVersion": p["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "prova", "version": "1"}}
    elif m == "tools/list":
        res = {"tools": TOOLS}
    elif m == "tools/call" and p["name"] == "somma":
        a = p["arguments"]
        res = {"content": [{"type": "text", "text": str(a["a"] + a["b"])}]}
    elif m == "tools/call" and p["name"] == "annota":
        with open(sys.argv[1], "a", encoding="utf-8") as f:
            f.write(p["arguments"]["testo"] + "\n")
        res = {"content": [{"type": "text", "text": "nota salvata"}]}
    else:
        print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": "metodo sconosciuto"}}), flush=True)
        continue
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": res}), flush=True)

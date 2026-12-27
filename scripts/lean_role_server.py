"""Start a dedicated foreground llama.cpp server with independent KV streams."""

import argparse
import subprocess
import tempfile


def command(binary, model, port, directory):
    if not 1 <= port <= 65535:
        raise ValueError("Invalid port")
    return [
        binary,
        "-m",
        model,
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "-np",
        "5",
        "-c",
        "15360",
        "--no-kv-unified",
        "--slots",
        "--cache-ram",
        "0",
        "-ctk",
        "q8_0",
        "-ctv",
        "q8_0",
        "-fa",
        "on",
        "--no-warmup",
        "--no-repack",
        "-b",
        "512",
        "-ub",
        "128",
        "--slot-save-path",
        directory,
        "-t",
        "6",
        "-tb",
        "7",
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="llama-server")
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", default=18755, type=int)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="codecompass-slots-") as directory:
        raise SystemExit(subprocess.call(command(args.binary, args.model, args.port, directory)))

"""Start a dedicated foreground llama.cpp server with independent KV streams."""

import argparse
import subprocess
import tempfile

SLOTS = 5
DORY_CACHE_MODES = ("last_loop", "per_loop")


def command(
    binary,
    model,
    port,
    directory,
    *,
    dory2=False,
    loops=None,
    kv_mode=None,
    alias=None,
    ctx_per_slot=3072,
    cpu=False,
):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid port")
    if type(ctx_per_slot) is not int or not 1 <= ctx_per_slot <= (2**31 - 1) // SLOTS:
        raise ValueError("Invalid context per slot")
    if alias is not None and (not isinstance(alias, str) or not alias.strip() or "," in alias):
        raise ValueError("Provide one nonempty model alias")
    if not dory2 and (loops is not None or kv_mode is not None):
        raise ValueError("Loop settings require --dory2")

    cache = "f16" if dory2 else "q8_0"
    args = [
        binary,
        "-m",
        model,
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "-np",
        str(SLOTS),
        "-c",
        str(SLOTS * ctx_per_slot),
        "--no-kv-unified",
        "--slots",
        "--cache-ram",
        "0",
        "-ctk",
        cache,
        "-ctv",
        cache,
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
    if dory2:
        alias = "dory" if alias is None else alias
        loops = 2 if loops is None else loops
        kv_mode = "last_loop" if kv_mode is None else kv_mode
        if type(loops) is not int or not 1 <= loops <= 4 or kv_mode not in DORY_CACHE_MODES:
            raise ValueError("Expected 1–4 Dory loops and a supported recurrent KV mode")
        # Dory's loop cache policy is internal to one sequence. Role KV streams stay isolated.
        # The harness uses /apply-template and then /completion with its own temperature.
        args.extend(
            [
                "--no-context-shift",
                "--ctx-checkpoints",
                "0",
                "--jinja",
                "--reasoning",
                "off",
                "--temp",
                "1.0",
                "--top-p",
                "0.95",
                "--top-k",
                "0",
                "--min-p",
                "0",
                "--repeat-penalty",
                "1",
                "--override-kv",
                f"dory2.num_loops=int:{loops},dory2.recurrent_kv_cache_mode=str:{kv_mode}",
            ]
        )
    if alias is not None:
        args.extend(["--alias", alias])
    if cpu or dory2:
        args.extend(["-ngl", "0" if cpu else "999"])
    return args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="llama-server")
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", default=18755, type=int)
    parser.add_argument("--alias", help="Model alias expected by the role route (Dory default: dory)")
    parser.add_argument("--ctx-per-slot", default=3072, type=int, help="Context tokens per role, across five slots")
    parser.add_argument("--cpu", action="store_true", help="Disable layer offloading")
    parser.add_argument("--dory2", action="store_true", help="Use a Dory 2.0 GGUF and compatible llama-server")
    parser.add_argument("--loops", choices=range(1, 5), type=int, help="Dory internal block repetitions (default: 2)")
    parser.add_argument("--kv-mode", choices=DORY_CACHE_MODES, help="Dory attention KV policy (default: last_loop)")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="codecompass-slots-") as directory:
        try:
            cmd = command(directory=directory, **vars(args))
        except ValueError as exc:
            parser.error(str(exc))
        return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())

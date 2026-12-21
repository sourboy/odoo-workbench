"""Synthetic benchmark. Optional tiktoken dependency, never submit project code to an LLM."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from impact_demo import example
from test_delivery import source
from odoo_dev.cli import main


def cases(folder):
    example(folder / "before")
    example(folder / "after", "x_delivery_code")
    source(folder / "code", 19)
    version = ["-v", "19"]
    compare = [str(folder / "after"), *version, "--before", str(folder / "before"),
               "--source", str(folder / "code")]
    return [
        (["plan", "Reporte contable con ClickHouse", *version, "--operation", "report",
          "--record-count", "1000000"], 0),
        (["analyze", *compare], 1),
        (["debug", "Error de acceso al imprimir", *version], 0),
        (["inspect", str(folder / "after")], 0),
        (["graph", "build", str(folder / "after"), *version], 0),
    ]


def benchmark(count):
    from toon_format import decode
    with TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        with patch.dict(os.environ, HOME=str(folder), ODOO_DEV_SOURCES=str(folder / "registry.json")):
            for args, expected in cases(folder):
                sizes, payloads = {}, {}
                for fmt in ("json", "compact", "toon"):
                    stdout = StringIO()
                    with redirect_stdout(stdout):
                        try:
                            main([*args, "--format", fmt])
                            status = 0
                        except SystemExit as exc:
                            status = exc.code
                    if status != expected:
                        raise RuntimeError(f"Unexpected status for {args[0]} {fmt}")
                    text = stdout.getvalue().rstrip("\n").replace(str(folder), "/demo")
                    sizes[fmt] = count(text)
                    payloads[fmt] = decode(text) if fmt == "toon" else json.loads(text)
                if payloads["compact"] != payloads["toon"]:
                    raise ValueError("TOON did not preserve the compact decision.")
                yield {"command": args[0], **sizes}


if __name__ == "__main__":
    import tiktoken
    codec = tiktoken.get_encoding("o200k_base")
    print(json.dumps(list(benchmark(lambda text: len(codec.encode_ordinary(text)))), indent=2))

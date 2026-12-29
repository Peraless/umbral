import argparse
import csv
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from .core import compare, contract, scan
from .report import render


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write(content)
            tmp.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def main(args=None):
    cli = argparse.ArgumentParser(prog="umbral", description="Audita entregas CSV con contratos JSON.")
    sub = cli.add_subparsers(dest="action", required=True)
    audit = sub.add_parser("scan", help="Evaluar una entrega")
    audit.add_argument("csv", type=Path)
    audit.add_argument("--contract", required=True, type=Path)
    audit.add_argument("--json", type=Path)
    audit.add_argument("--html", type=Path)
    audit.add_argument("--baseline", type=Path, help="Informe JSON anterior para comparar entregas")
    audit.add_argument("--delimiter", choices=[",", ";", "|"], default=",")
    audit.add_argument("--strict", action="store_true", help="Salir con 1 si hay hallazgos")
    diff = sub.add_parser("diff", help="Comparar informes JSON")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    opts = cli.parse_args(args)
    try:
        if opts.action == "diff":
            reports = [json.loads(p.read_text(encoding="utf-8")) for p in (opts.before, opts.after)]
            print(json.dumps(compare(*reports), ensure_ascii=False, indent=2))
            return 0
        paths = [p.resolve() for p in (opts.csv, opts.contract, opts.html, opts.json, opts.baseline) if p]
        if len(paths) != len(set(paths)):
            raise ValueError("Cada entrada y salida requiere una ruta distinta.")
        report = scan(opts.csv, contract(opts.contract), opts.delimiter)
        changes = compare(json.loads(opts.baseline.read_text(encoding="utf-8")), report) if opts.baseline else None
        if opts.json:
            write(opts.json, json.dumps(report, ensure_ascii=False, indent=2))
        if opts.html:
            write(opts.html, render(report, changes))
        print(f"{report['rows']} registros | {report['bad_rows']} filas con errores | "
              f"{len(report['issues'])} hallazgos")
        return int(opts.strict and bool(report["issues"]))
    except (OSError, ValueError, csv.Error, KeyError, TypeError) as exc:
        print(f"umbral: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

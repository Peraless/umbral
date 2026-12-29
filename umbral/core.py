"""Contract validation and streaming inspection for delimited deliveries."""
import csv
import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation


def contract(path):
    spec = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(spec, dict) or set(spec) != {"name", "key", "columns"}:
        raise ValueError("El contrato requiere name, key y columns.")
    cols = spec["columns"]
    if not isinstance(cols, dict) or not cols or spec["key"] not in cols:
        raise ValueError("La clave debe existir en columns.")
    for col, rule in cols.items():
        allowed = {"type", "required", "min", "max", "choices"}
        if not isinstance(rule, dict) or set(rule) - allowed:
            raise ValueError(f"Regla desconocida en {col}.")
        if rule.get("type") not in ("text", "integer", "decimal", "date"):
            raise ValueError(f"Tipo desconocido en {col}.")
        if "required" in rule and type(rule["required"]) is not bool:
            raise ValueError(f"required debe ser booleano en {col}.")
        if "choices" in rule and (not isinstance(rule["choices"], list)
                                  or not all(isinstance(v, str) for v in rule["choices"])):
            raise ValueError(f"choices debe contener textos en {col}.")
        for bound in ("min", "max"):
            if bound in rule and (rule["type"] not in ("integer", "decimal")
                                  or type(rule[bound]) not in (int, float)
                                  or not Decimal(str(rule[bound])).is_finite()):
                raise ValueError(f"Límite inválido en {col}.")
        if "min" in rule and "max" in rule and rule["min"] > rule["max"]:
            raise ValueError(f"Rango invertido en {col}.")
    return spec


def failures(value, rule, is_key):
    if not value:
        if is_key or rule.get("required"):
            yield "required"
        return
    kind = rule["type"]
    try:
        if kind == "date":
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError
        if kind in ("integer", "decimal"):
            pattern = r"[+-]?\d+" if kind == "integer" else r"[+-]?\d+(?:\.\d+)?"
            if not re.fullmatch(pattern, value, re.ASCII):
                raise ValueError
            number = Decimal(value)
            if ("min" in rule and number < Decimal(str(rule["min"]))) or (
                    "max" in rule and number > Decimal(str(rule["max"]))):
                yield "range"
    except (ValueError, InvalidOperation):
        yield "type"
    if "choices" in rule and value not in rule["choices"]:
        yield "choice"


def scan(path, spec, delimiter=","):
    issues, seen = [], set()
    empty = Counter()
    row_count = bad_rows = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        header = next(reader, [])
        if len(set(header)) != len(header) or "" in header:
            raise ValueError("Hay encabezados repetidos o vacíos.")
        missing = spec["columns"].keys() - set(header)
        if missing:
            raise ValueError("Faltan columnas: " + ", ".join(sorted(missing)))
        for row_count, row in enumerate(reader, 1):
            record = dict(zip(header, row))
            key = record.get(spec["key"], "").strip()
            start = len(issues)

            def log(col, code):
                issues.append(dict(row=row_count, key=key, column=col, rule=code))

            if len(row) != len(header):
                log("*", "width")
            if key and key in seen:
                log(spec["key"], "duplicate")
            if key:
                seen.add(key)
            for col, rule in spec["columns"].items():
                value = record.get(col, "").strip()
                empty[col] += int(not value)
                for code in failures(value, rule, col == spec["key"]):
                    log(col, code)
            bad_rows += int(len(issues) != start)
    return dict(version=1, source=path.name, contract=spec, rows=row_count,
                bad_rows=bad_rows, empty=dict(empty), issues=issues)


def compare(old, new):
    if old["version"] != 1 or new["version"] != 1 or old["contract"] != new["contract"]:
        raise ValueError("La comparación requiere el mismo contrato y versión.")

    def counts(report):
        return Counter((i["key"], i["column"], i["rule"]) for i in report["issues"])

    a, b = counts(old), counts(new)

    def entries(counter):
        return [dict(key=k, column=c, rule=r, count=n)
                for (k, c, r), n in sorted(counter.items())]

    return dict(added=entries(b-a), resolved=entries(a-b), persistent=sum((a & b).values()))

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from umbral.__main__ import main
from umbral.core import compare, contract, failures, scan
from umbral.report import render


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.file = self.root / "data.csv"
        self.spec = {"name": "QA", "key": "id", "columns": {"id": {"type": "text"},
                     "qty": {"type": "integer", "min": 1, "required": True}}}
        self.schema = self.root / "schema.json"
        self.schema.write_text(json.dumps(self.spec))

    def audit(self, data):
        self.file.write_text(data, encoding="utf-8-sig")
        return scan(self.file, self.spec)

    def test_duplicate_missing_range_and_row_width(self):
        r = self.audit("id,qty\na,2\na,-1\nb\n,4\n")
        self.assertEqual((r["rows"], r["bad_rows"]), (4, 3))
        self.assertCountEqual([i["rule"] for i in r["issues"]],
                              ["duplicate", "range", "width", "required", "required"])

    def test_reordered_delivery_matches_by_key_and_rule(self):
        a = self.audit("id,qty\na,-2\nb,x\nc,x\n")
        b = self.audit("id,qty\nc,x\nb,1\na,-1\nd,\n")
        delta = compare(a, b)
        self.assertEqual(delta["persistent"], 2)
        self.assertEqual(delta["added"][0]["key"], "d")
        self.assertEqual(delta["resolved"][0]["key"], "b")

    def test_header_only(self):
        r = self.audit("qty,id\n")
        self.assertEqual(r["rows"], 0)
        self.assertIn("0 de 0", render(r))

    def test_html_escapes_input(self):
        r = self.audit("id,qty\n<script>evil()</script>,x\n")
        self.assertNotIn("<script>evil()", render(r, compare(r, r)))

    def test_calendar_and_decimal(self):
        for value, kind in [("2025-02-29","date"),("20240301","date"),("nan","decimal"),("1.2","integer")]:
            self.assertEqual(list(failures(value, {"type":kind}, False)), ["type"])
        self.assertEqual(list(failures("2024-02-29", {"type":"date"}, False)), [])

    def test_schema_errors(self):
        with self.assertRaises(ValueError):
            self.audit("id,id\n")
        self.spec["columns"]["qty"]["max"] = -1
        self.schema.write_text(json.dumps(self.spec))
        with self.assertRaises(ValueError):
            contract(self.schema)

    def test_cli_exit_codes_and_input_protection(self):
        self.audit("id,qty\na,0\n")
        args = ["scan",str(self.file),"--contract",str(self.schema)]
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(args+["--strict"]), 1)
            self.assertEqual(main(args+["--json",str(self.file)]), 2)
            self.assertEqual(main(args+["--html",str(self.root/"a.html")]), 0)
        self.assertTrue((self.root/"a.html").exists())

    def test_incompatible_contracts(self):
        r = self.audit("id,qty\na,2\n")
        with self.assertRaises(ValueError):
            compare(r, {**r, "contract": {}})

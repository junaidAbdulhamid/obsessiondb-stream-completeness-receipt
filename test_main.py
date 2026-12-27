import copy
import json
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
from main import receipt

ROOT=Path(__file__).resolve().parent

class Tests(unittest.TestCase):
    def setUp(self):
        self.doc=json.loads((ROOT/"demo.json").read_text())
    def rows(self):
        return {p["partition"]:p for p in receipt(self.doc)["partitions"]}
    def test_demo(self):
        report=receipt(self.doc)
        self.assertEqual((report["status"],report["ready_partitions"]),("HOLD",1))
        rows=self.rows()
        self.assertEqual(rows["room-a"]["missing_ranges"],[[22,22]])
        self.assertEqual(rows["room-a"]["duplicate_rows"],1)
        self.assertEqual(rows["room-a"]["after_window_rows"],1)
        self.assertEqual(rows["room-b"]["conflicting_offsets"],[11])
        self.assertEqual(rows["room-b"]["missing_offsets"],0)
        self.assertEqual(rows["room-c"]["status"],"READY")
        self.assertEqual(rows["room-c"]["before_window_rows"],1)
    def test_ready(self):
        self.doc["observations"].append({"partition":"room-a","offset":22,"event_token":"a22"})
        self.doc["observations"]=[r for r in self.doc["observations"] if r["event_token"]!="b11-changed"]
        self.assertEqual(receipt(self.doc)["status"],"READY")
    def test_empty_huge_window_compact(self):
        self.doc={"windows":[{"partition":"x","start":0,"end":2**63-1}],"observations":[]}
        row=self.rows()["x"]
        self.assertEqual(row["missing_offsets"],2**63)
        self.assertEqual(row["missing_ranges"],[[0,2**63-1]])
    def test_boundary_and_internal_gaps(self):
        self.doc={"windows":[{"partition":"x","start":0,"end":10}],"observations":[
          {"partition":"x","offset":8,"event_token":"a"},{"partition":"x","offset":2,"event_token":"b"},
          {"partition":"x","offset":3,"event_token":"c"}]}
        self.assertEqual(self.rows()["x"]["missing_ranges"],[[0,1],[4,7],[9,10]])
    def test_order_invariance(self):
        r=receipt(self.doc)
        self.doc["observations"].reverse()
        self.assertEqual(receipt(self.doc),r)
    def test_repeat_conflicting_token(self):
        self.doc["observations"].append({"partition":"room-b","offset":11,"event_token":"b11-changed"})
        self.assertEqual(self.rows()["room-b"]["duplicate_rows"],1)
        self.assertEqual(self.rows()["room-b"]["conflicting_offsets"],[11])
    def test_invalid(self):
        for mutate in [
            lambda d:d["observations"][0].update(offset=True),
            lambda d:d["observations"][0].update(offset=2**63),
            lambda d:d["observations"][0].update(partition="unknown"),
            lambda d:d["observations"][0].update(event_token=""),
            lambda d:d["windows"].append(copy.deepcopy(d["windows"][0])),
            lambda d:d["windows"][0].update(start=100),
            lambda d:d["windows"].clear(),
            lambda d:d["observations"][0].update(extra=2)
        ]:
            d=copy.deepcopy(self.doc);mutate(d)
            with self.subTest(),self.assertRaises(ValueError):receipt(d)
    def cli(self,raw):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.json";p.write_text(raw)
            return subprocess.run([sys.executable,str(ROOT/"main.py"),str(p)],capture_output=True,text=True)
    def test_cli(self):
        r=self.cli(json.dumps(self.doc));self.assertEqual(r.returncode,1)
        self.assertEqual(json.loads(r.stdout)["ready_partitions"],1)
        self.doc["windows"]=[self.doc["windows"][2]]
        self.doc["observations"]=[r for r in self.doc["observations"] if r["partition"]=="room-c"]
        self.assertEqual(self.cli(json.dumps(self.doc)).returncode,0)
    def test_cli_malformed(self):
        raw=(ROOT/"demo.json").read_text()
        for case in ['{"windows":null,'+raw[raw.index("{")+1:],
                     raw.replace('"offset":23','"offset":22,"offset":23',1),
                     '{}','['*15000+']'*15000]:
            with self.subTest():
                r=self.cli(case)
                self.assertEqual(r.returncode,2)
                self.assertEqual(r.stdout,"")
                self.assertIn("invalid input",r.stderr)
if __name__=="__main__":unittest.main()

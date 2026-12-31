import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"desktop"))
from boss_search import search, select_jobs


class SearchTests(unittest.TestCase):
    def test_public_only(self):
        job=dict(jobName="前端", encryptJobId="job~", skills=["Vue"], securityId="secret", bossName="private")
        result=select_jobs(json.dumps(dict(ok=True,schema_version="1",data=dict(jobList=[job]))))
        self.assertEqual(result[0]["skills"],["Vue"])
        self.assertNotIn("secret",str(result))
        self.assertNotIn("private",str(result))

    def test_errors(self):
        for data in ['{}','{"ok":false}','[{"jobName":"X"}]','[]x']:
            with self.assertRaises(ValueError):
                select_jobs(data)
        self.assertEqual(select_jobs('{"jobList":[]}'),[])

    @patch("boss_search.subprocess.run")
    def test_query(self,run):
        for q in ("--help","A&dir","手机号13800000000","x@a.cn"):
            with self.assertRaises(ValueError):
                search("boss.exe",q)
        run.assert_not_called()
        run.return_value.stdout=b"[]"
        search("boss.exe","C++ 开发")
        self.assertEqual(run.call_args.args[0],["boss.exe","search","C++ 开发","--json"])

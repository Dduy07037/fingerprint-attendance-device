"""Real-only CLI parser/Unicode tests with disposable non-biometric records."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from src.database import Database
from src.attendance import Application
from types import SimpleNamespace
from src.privacy import protect,unprotect


class CLIUnicodeTests(unittest.TestCase):
    def load_entrypoint(self):
        spec=importlib.util.spec_from_file_location('group14_cli_unicode_test',PROJECT/'main.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_student_list_is_utf8_even_under_cp1252_pipes(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Database(Path(folder)/'elan_research.db','REAL_ELAN_EXPERIMENTAL')
            sensor=SimpleNamespace(mode='REAL_ELAN_EXPERIMENTAL')
            app=Application(db,sensor);app.login('synthetic-cli-only-password')
            artificial=b'CLI DPAPI test bytes, no fingerprint pixels'
            self.assertEqual(unprotect(protect(artificial,sensor.mode),sensor.mode),artificial)
            name='Nguyễn Đặng Đức'
            db.add_student('SV990',name)
            # Only the interactive password prompt is replaced. The application
            # still validates that password against this disposable DB record.
            wrapper=("import getpass,runpy,sys;from types import SimpleNamespace;import src.sensor as boundary;"
                     "boundary.ElanSensor=lambda:SimpleNamespace(mode='REAL_ELAN_EXPERIMENTAL');"
                     "getpass.getpass=lambda prompt:'synthetic-cli-only-password';"
                     "runpy.run_path('main.py',run_name='__main__')")
            env={**os.environ,'PYTHONIOENCODING':'cp1252'}
            result=subprocess.run([sys.executable,'-c',wrapper,'--data-dir',folder,'student','list'],
                                  cwd=PROJECT,env=env,stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr.decode('cp1252',errors='replace'))
            rows=json.loads(result.stdout.decode('utf-8'))
            self.assertEqual(rows[0]['name'],name)
            self.assertEqual(rows[0]['student_id'],'SV990')

    def test_pythonw_missing_standard_streams_do_not_break_startup(self):
        module=self.load_entrypoint()
        with patch.object(module.sys,'stdout',None),patch.object(module.sys,'stderr',None),patch.object(module.sys,'argv',['main.py','--help']):
            with self.assertRaises(SystemExit) as result:
                module.main()
            self.assertEqual(result.exception.code,0)

    def test_test_double_streams_without_reconfigure_are_supported(self):
        module=self.load_entrypoint();out,err=io.StringIO(),io.StringIO()
        with patch.object(module.sys,'stdout',out),patch.object(module.sys,'stderr',err),patch.object(module.sys,'argv',['main.py','--help']):
            with self.assertRaises(SystemExit) as result:
                module.main()
            self.assertEqual(result.exception.code,0)
        self.assertIn('--diagnose',out.getvalue())
        self.assertIn('--data-dir',out.getvalue())
        self.assertNotIn('--simulation',out.getvalue())


if __name__=='__main__':
    unittest.main(verbosity=2)

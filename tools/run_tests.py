"""Record per-case software test results and durations as a reproducible artifact."""
import io,json,sys,time,unittest
from pathlib import Path
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'final_project'))

class Result(unittest.TextTestResult):
    def startTest(self,test):
        self.started=time.perf_counter();super().startTest(test)
    def addSuccess(self,test):
        results.append({'test':test.id(),'status':'PASS','seconds':time.perf_counter()-self.started});super().addSuccess(test)
    def addFailure(self,test,err):
        results.append({'test':test.id(),'status':'FAIL'});super().addFailure(test,err)
    def addError(self,test,err):
        results.append({'test':test.id(),'status':'ERROR'});super().addError(test,err)
    def addSkip(self,test,reason):
        results.append({'test':test.id(),'status':'SKIP','reason':reason});super().addSkip(test,reason)

results=[]
Path('audit').mkdir(exist_ok=True)
stream=io.StringIO()
suite=unittest.defaultTestLoader.discover('final_project/tests')
run=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Result).run(suite)
Path('audit/test_run.txt').write_text(stream.getvalue(),encoding='utf-8')
Path('audit/test_results.json').write_text(json.dumps({'successful':run.wasSuccessful(),'tests_run':run.testsRun,'mode':'SYNTHETIC software tests (DPAPI test uses artificial bytes)','cases':results},indent=2),encoding='utf-8')
print(stream.getvalue());sys.exit(0 if run.wasSuccessful() else 1)

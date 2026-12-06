"""Qt widget integration smoke using injected SYNTHETIC pixels, never WBF.

This developer check does not add a simulation entry point to the product.
Every database belongs to TemporaryDirectory; no production profile is opened.
"""
import os
os.environ.setdefault('QT_QPA_PLATFORM','windows' if os.name=='nt' else 'offscreen')
from pathlib import Path
import json,sys,tempfile,time
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'final_project'))
from PySide6.QtCore import QCoreApplication,QEvent
from PySide6.QtWidgets import QApplication,QComboBox,QMessageBox
import numpy as np
from src.attendance import Application
from src.database import Database
from src.sensor import SyntheticSensor,synthetic_image
from src.gui import Window
from src.design import apply_theme

if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
qt=QApplication.instance() or QApplication([])
apply_theme(qt)
pages=['Dashboard','Students','Enrollment','Attendance','Sessions','Quality Analysis','Experiments','Settings']
def pump():qt.processEvents();time.sleep(.005)
def wait(window):
    deadline=time.monotonic()+10
    while window.busy and time.monotonic()<deadline:pump()
    assert not window.busy,'Qt worker exceeded timeout'
    pump()
def set_value(window,key,value):
    control=window.controls[key]
    if isinstance(control,QComboBox):
        index=control.findData(value)
        if index<0:index=control.findText(str(value))
        assert index>=0,'Missing fixture selection: '+key
        control.setCurrentIndex(index)
    else:control.setText(str(value))
    pump()

with tempfile.TemporaryDirectory() as temp,\
     patch('src.sensor.library',side_effect=AssertionError('WBF forbidden in software smoke')),\
     patch.object(QMessageBox,'warning') as warning,\
     patch.object(QMessageBox,'critical') as critical:
    app=Application(Database(Path(temp)/'software_fixture.db','SIMULATION'),SyntheticSensor())
    app.login('disposable-software-test-password')
    window=Window(app,auto_diagnose=False)
    window.setWindowTitle('KIỂM THỬ TỰ ĐỘNG — dữ liệu tổng hợp')
    try:
        window.show();pump()
        for page in pages:window.show_page(page);pump()
        window.readiness={'ready_for_capture':True,'status':'TEST_FIXTURE',
                          'reason':'Injected pixels only; no physical readiness claim'}
        window.show_page('Students');set_value(window,'student_id','SV_SMOKE');set_value(window,'student_name','Kiểm thử phần mềm')
        window.add_student();assert len(app.db.students())==1
        window.show_page('Enrollment');window.checks['en_consent'].setChecked(True);window.start_enrollment()
        window.capture_enrollment();wait(window);assert len(window.draft.samples)==1 and not window.draft.done
        for _ in range(window.draft.target_samples-1):window.capture_enrollment();wait(window)
        assert window.draft.done
        assert len(app.db.query('SELECT * FROM templates'))==1
        window.show_page('Sessions');set_value(window,'session_id','BUOI_SMOKE');window.create_session();window.change_session('OPEN')
        window.show_page('Attendance');window.checks['at_consent'].setChecked(True);window.attend();wait(window)
        assert app.db.query('SELECT COUNT(*) n FROM attendance')[0]['n']==1
        window.attend();wait(window);assert app.db.query('SELECT COUNT(*) n FROM attendance')[0]['n']==1
        assert 'đã điểm danh' in window.results['Attendance'].text().lower()
        window.show_page('Quality Analysis');window.checks['q_consent'].setChecked(True);window.quality_capture();wait(window)
        assert float(window.q_summary.values['Q'].text())>0
        assert len(window.q_previews)==3
        assert np.array_equal(window.q_previews[0].array,synthetic_image())
        assert all(preview.array.shape==(80,80) for preview in window.q_previews)
        warning.assert_not_called();critical.assert_not_called()
        result={'status':'PASS','framework':'PySide6 Qt','mode':'SIMULATION',
                'proof_boundary':'Injected SYNTHETIC software fixture only; not ELAN hardware evidence',
                'physical_capture_called':False,'temporary_database':True,'pages_built':pages,
                'workflow':'add -> six captures -> template -> open session -> attendance -> duplicate -> quality previews',
                'real_capture':'HUMAN INPUT REQUIRED'}
    finally:
        window.cancel.set();window.close();pump();window.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
output=Path(__file__).resolve().parents[1]/'audit/gui_smoke.json'
output.parent.mkdir(exist_ok=True)
output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))

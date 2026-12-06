"""Qt fixtures use temporary databases and injected artificial pixels, never WBF."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','windows' if os.name=='nt' else 'offscreen')
from pathlib import Path
import tempfile,time,unittest
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication,QEvent
from PySide6.QtWidgets import QApplication,QComboBox,QDialog,QInputDialog,QLabel,QLineEdit,QMessageBox
from src.attendance import Application
from src.database import Database
from src.sensor import SyntheticSensor,SensorError

class QtFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt=QApplication.instance() or QApplication([])
        from src.design import apply_theme
        apply_theme(cls.qt)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'fixture.db'
        self.app=Application(Database(self.path,'SIMULATION'),SyntheticSensor());self.window=None
        self.patches=[patch.object(QMessageBox,'critical'),patch.object(QMessageBox,'warning'),
            patch.object(QMessageBox,'information'),patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes),
            patch.object(QInputDialog,'getText',return_value=('',False)),
            patch.object(QDialog,'exec',return_value=QDialog.DialogCode.Rejected),
            patch('src.sensor.library',side_effect=AssertionError('Hardware access forbidden in Qt tests'))]
        self.mocks=[p.start() for p in self.patches];self.open_window()
    def tearDown(self):
        if self.window is not None:
            self.window.cancel.set();self.window.close();deadline=time.monotonic()+5
            while self.window.busy and time.monotonic()<deadline:self.pump(.01)
            self.window.close();self.window.deleteLater();self.pump(.03)
            QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()
    def open_window(self):
        from src.gui import Window
        self.window=Window(self.app,auto_diagnose=False)
        self.original_title=self.window.windowTitle()
        self.window.setWindowTitle('KIỂM THỬ TỰ ĐỘNG — dữ liệu tổng hợp')
        self.window.resize(1100,740);self.window.show();self.pump(.03)
    def pump(self,seconds=.02):
        end=time.monotonic()+seconds
        while time.monotonic()<end:self.qt.processEvents();time.sleep(.002)
    def wait(self):
        deadline=time.monotonic()+10
        while self.window.busy and time.monotonic()<deadline:self.pump(.01)
        self.assertFalse(self.window.busy,'Qt background task did not finish');self.pump(.03)
    def set(self,key,value):
        c=self.window.controls[key]
        if isinstance(c,QComboBox):
            i=c.findData(value)
            if i<0:i=c.findText(str(value))
            if i>=0:c.setCurrentIndex(i)
            elif c.isEditable():c.setEditText(str(value))
            else:self.fail('Missing option '+str(value)+' in '+key)
        else:self.assertIsInstance(c,QLineEdit);c.setText(str(value))
        self.pump(.01)
    def check(self,key,value=True):self.window.checks[key].setChecked(value);self.pump(.01)
    def attempt(self,callback):
        try:return callback()
        except (ValueError,PermissionError,SensorError) as exc:return exc
    def unlock(self):
        self.login_answers([('qt-test-password',True),('qt-test-password',True)])
        self.assertTrue(self.app.admin)
    def login_answers(self,answers):
        def fill(dialog):
            entries=dialog.findChildren(QLineEdit)
            for entry,(value,accepted) in zip(entries,answers):
                self.assertEqual(entry.echoMode(),QLineEdit.EchoMode.Password)
                if not accepted:return QDialog.DialogCode.Rejected
                entry.setText(value)
            return QDialog.DialogCode.Accepted
        with patch.object(QDialog,'exec',fill):return self.window.login()
    def student(self,sid='SV009',name='Nguyễn Đặng Đức'):
        self.window.show_page('Students');self.set('student_id',sid);self.set('student_name',name);self.window.add_student();self.pump()
    def enrollment(self):
        self.window.show_page('Enrollment');self.check('en_consent');self.window.start_enrollment()
        for _ in range(self.window.draft.target_samples):self.window.capture_enrollment();self.wait()
        self.assertTrue(self.window.draft.done)
    def session(self,sid='LOP009'):
        self.window.show_page('Sessions');self.set('session_id',sid);self.window.create_session();self.window.change_session('OPEN');self.pump()
    def result(self,page):return self.window.results[page].text()
    def text(self):return '\n'.join(label.text() for label in self.window.findChildren(QLabel))
    def allow_capture(self):
        self.window.readiness={'ready_for_capture':True,'status':'RAW_SESSION_READY','raw_open_hresult':'0x00000000',
            'units':[{'description':'TEST FIXTURE'}],'reason':'Test fixture only','human_action':'No hardware access'}

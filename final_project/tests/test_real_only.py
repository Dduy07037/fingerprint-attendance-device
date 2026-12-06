"""Real-only entry points and Qt layout/accessibility acceptance boundaries."""
import importlib.util,io,json
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
from PySide6.QtCore import QAbstractAnimation,QPointF,QEvent
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QScrollArea
from qt_test_helpers import QtFixture

class RealOnlyEntrypoint(unittest.TestCase):
    def entrypoint(self):
        path=Path(__file__).resolve().parents[1]/'main.py'
        spec=importlib.util.spec_from_file_location('real_only_entrypoint_test',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module
    def test_simulation_argument_is_rejected_before_window_or_hardware(self):
        module=self.entrypoint()
        with tempfile.TemporaryDirectory() as folder,patch.object(module.sys,'argv',['main.py','--simulation','--data-dir',folder]),\
             patch.object(module.sys,'stderr',io.StringIO()),patch('src.gui.Window',side_effect=AssertionError('Rejected CLI cannot construct UI')),\
             patch('src.sensor.library',side_effect=AssertionError('CLI parser cannot touch WBF')):
            with self.assertRaises(SystemExit) as result:module.main()
            self.assertEqual(result.exception.code,2)
            self.assertFalse(list(Path(folder).glob('*.db')))
    def test_diagnose_remains_read_only_json_without_constructing_window(self):
        module=self.entrypoint();out=io.StringIO()
        diagnostic={'units':[{'description':'Boundary fixture only'}],'capture_checked':False,'capture':'HUMAN INPUT REQUIRED'}
        with patch.object(module.sys,'argv',['main.py','--diagnose']),patch.object(module.sys,'stdout',out),\
             patch.object(module,'diagnose',return_value=diagnostic) as diagnose,\
             patch('src.gui.Window',side_effect=AssertionError('Diagnostic must not construct UI')):
            module.main()
        self.assertEqual(json.loads(out.getvalue()),diagnostic);diagnose.assert_called_once()

class QtLayoutAccessibility(QtFixture):
    def test_admin_relaunch_preserves_custom_profile_without_spawning_uac(self):
        with patch('src.gui.subprocess.Popen') as spawn:
            self.window.open_admin_launcher()
        spawn.assert_called_once()
        arguments=spawn.call_args.args[0]
        self.assertIn('-DataDir',arguments)
        location=arguments[arguments.index('-DataDir')+1]
        self.assertEqual(Path(location).resolve(),self.app.db.path.parent.resolve())
        self.assertTrue(any(str(value).endswith('start_elan_admin.ps1') for value in arguments))

    def test_all_pages_fit_target_logical_sizes_without_horizontal_scroll(self):
        for width,height in ((1024,768),(1280,720),(1366,768),(1600,900),(1920,1080)):
            self.window.resize(width,height);self.pump(.03)
            for page in ('Dashboard','Attendance','Quality Analysis','Students','Enrollment','Sessions','Experiments','Settings'):
                with self.subTest(size=(width,height),page=page):
                    self.window.show_page(page);self.pump(.02)
                    self.assertEqual(self.window.current,page)
                    for area in self.window.findChildren(QScrollArea):
                        if area.isVisible():self.assertEqual(area.horizontalScrollBar().maximum(),0)
    def test_reduce_motion_preference_disables_transition_animations(self):
        self.window.set_reduce_motion(True)
        for page in ('Attendance','Quality Analysis','Students','Settings'):
            self.window.show_page(page);self.pump(.03)
            from src.ui_components import Button
            # These buttons did not exist when the preference was changed.
            # Exercise their hover behavior instead of only inspecting a flag.
            for button in self.window.pages[page].findChildren(Button):
                button.enterEvent(QEnterEvent(QPointF(1,1),QPointF(1,1),QPointF(1,1)))
                self.assertFalse(any(a.state()==QAbstractAnimation.State.Running for a in button.findChildren(QAbstractAnimation)))
                button.leaveEvent(QEvent(QEvent.Type.Leave))
            active=[a for a in self.window.findChildren(QAbstractAnimation) if a.state()==QAbstractAnimation.State.Running]
            self.assertEqual(active,[],'Reduce Motion must disable nonessential page transitions')

if __name__=='__main__':unittest.main()

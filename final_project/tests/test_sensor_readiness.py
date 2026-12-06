"""Read-only WBF readiness and visible-capture protocol regressions.

No test calls a real biometric capture or modifies Windows privileges.
"""
import ctypes as ct
from contextlib import ExitStack
import io
import json
from pathlib import Path
import sys
import subprocess
import threading
import time
import unittest
from unittest.mock import MagicMock,patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src import sensor
from src.capture_prompt import CapturePromptController,foreground_belongs_to_process,run_capture_prompt,CapturePromptCancelled


class FakeWBF:
    def __init__(self,enum_hr=0,open_hr=0,count=1,close_hr=0):
        self.enum_hr,self.open_hr,self.count,self.close_hr=enum_hr,open_hr,count,close_hr
        self.units=(sensor.UnitSchema*max(count,1))()
        if count:
            self.units[0].UnitId=70
            self.units[0].Description='ELAN WBF Fingerprint Sensor'
            self.units[0].Manufacturer='Elan Microelectronics Corporation'
            self.units[0].Model='eFSA80SA'
            self.units[0].Capabilities=17
        self.WinBioFree=MagicMock()
        self.WinBioCaptureSample=MagicMock(side_effect=AssertionError('Readiness must never capture'))
        self.WinBioCloseSession=MagicMock(return_value=close_hr)
        self.WinBioOpenSession=MagicMock(side_effect=self.open)

    def WinBioEnumBiometricUnits(self,factor,units,count):
        if self.count:
            ct.cast(units,ct.POINTER(ct.POINTER(sensor.UnitSchema)))[0]=ct.cast(self.units,ct.POINTER(sensor.UnitSchema))
        count._obj.value=self.count
        return self.enum_hr

    def open(self,*args):
        if not self.open_hr:
            args[-1]._obj.value=123
        return self.open_hr


class ReadinessTests(unittest.TestCase):
    def diagnose(self,dll,elevated=False):
        with patch('src.sensor.library',return_value=dll),patch('src.sensor.process_token_info',return_value={'is_elevated':elevated,'elevation_error':''}):
            result=sensor.diagnose()
        dll.WinBioCaptureSample.assert_not_called()
        self.assertFalse(result['capture_checked'])


        self.assertEqual(result['capture'],'HUMAN INPUT REQUIRED')
        json.dumps(result,allow_nan=False)
        return result

    def test_raw_session_success_closes_without_claiming_capture_pass(self):
        dll=FakeWBF();result=self.diagnose(dll,True)
        self.assertEqual(result['status'],'RAW_SESSION_READY')
        self.assertTrue(result['ready_for_capture'])
        self.assertTrue(result['is_elevated'])
        self.assertEqual(result['raw_open_hresult'],'0x00000000')
        self.assertEqual(result['raw_close_hresult'],'0x00000000')
        self.assertEqual(result['units'][0]['unit_id'],70)
        self.assertEqual(result['units'][0]['capabilities'],17)
        dll.WinBioFree.assert_called_once()
        dll.WinBioCloseSession.assert_called_once()
        self.assertEqual(dll.WinBioOpenSession.call_args.args[:5],(8,1,1,None,0))

    def test_access_denied_and_unelevated_has_manual_action(self):
        dll=FakeWBF(open_hr=-2147024891);result=self.diagnose(dll,False)
        self.assertEqual(result['raw_open_hresult'],'0x80070005')
        self.assertEqual(result['status'],'NEEDS_ELEVATED_LAUNCH')
        self.assertFalse(result['ready_for_capture'])
        self.assertIn('START_PROJECT.bat',result['human_action'])
        dll.WinBioCloseSession.assert_not_called()

    def test_access_denied_when_elevated_does_not_promise_elevation_fix(self):
        result=self.diagnose(FakeWBF(open_hr=0x80070005),True)
        self.assertEqual(result['status'],'RAW_ACCESS_DENIED')
        self.assertNotIn('Run as administrator',result['human_action'])

    def test_unknown_token_state_is_not_reported_as_false(self):
        result=self.diagnose(FakeWBF(open_hr=0x80070005),None)
        self.assertIsNone(result['is_elevated'])
        self.assertEqual(result['status'],'RAW_ACCESS_DENIED')

    def test_empty_sensor_list_does_not_open_raw(self):
        dll=FakeWBF(count=0);result=self.diagnose(dll)
        self.assertEqual(result['status'],'NO_SENSOR')
        self.assertIsNone(result['raw_open_hresult'])
        dll.WinBioOpenSession.assert_not_called()

    def test_enumeration_failure_frees_any_returned_buffer(self):
        dll=FakeWBF(enum_hr=0x80004005);result=self.diagnose(dll)
        self.assertEqual(result['status'],'ENUMERATION_FAILED')
        self.assertEqual(result['enumeration_hresult'],'0x80004005')
        dll.WinBioFree.assert_called_once()
        dll.WinBioOpenSession.assert_not_called()

    def test_close_failure_not_reported_ready(self):
        result=self.diagnose(FakeWBF(close_hr=0x80004005),True)
        self.assertEqual(result['status'],'SESSION_CLOSE_FAILED')
        self.assertFalse(result['ready_for_capture'])

    def test_unsupported_raw_is_explained(self):
        result=self.diagnose(FakeWBF(open_hr=0x80004001),True)
        self.assertEqual(result['status'],'RAW_UNSUPPORTED')

    def test_wbf_missing_is_structured(self):
        with patch('src.sensor.library',side_effect=OSError('DLL missing')),patch('src.sensor.process_token_info',return_value={'is_elevated':None,'elevation_error':'unknown'}):
            result=sensor.diagnose()
        self.assertEqual(result['status'],'WBF_UNAVAILABLE')
        self.assertIn('DLL missing',result['error'])
        self.assertFalse(result['capture_checked'])


@unittest.skipUnless(sensor.os.name=='nt','Windows token API bindings')
class ProcessTokenTests(unittest.TestCase):
    def token_dlls(self,elevated,success=True):
        kernel,security=MagicMock(),MagicMock()
        kernel.GetCurrentProcess.return_value=11
        def open_token(process,access,token):
            self.assertEqual(access,8)
            token._obj.value=22
            return 1
        def token_info(token,info_class,buffer,size,length):
            self.assertEqual(info_class,20)
            self.assertEqual(size,4)
            buffer._obj.value=int(elevated)
            length._obj.value=4
            return int(success)
        security.OpenProcessToken.side_effect=open_token
        security.GetTokenInformation.side_effect=token_info
        return kernel,security

    def test_queries_actual_elevation_flag_and_closes_token(self):
        for flag in (False,True):
            with self.subTest(flag=flag):
                kernel,security=self.token_dlls(flag)
                with patch('src.sensor.ct.WinDLL',side_effect=[kernel,security]):
                    result=sensor.process_token_info()
                self.assertIs(result['is_elevated'],flag)
                kernel.CloseHandle.assert_called_once()

    def test_failed_token_query_is_unknown_and_handle_still_closed(self):
        kernel,security=self.token_dlls(False,False)
        with patch('src.sensor.ct.WinDLL',side_effect=[kernel,security]):
            result=sensor.process_token_info()
        self.assertIsNone(result['is_elevated'])
        self.assertTrue(result['elevation_error'])
        kernel.CloseHandle.assert_called_once()


class CapturePromptProtocolTests(unittest.TestCase):
    def wait_result(self,controller):
        deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            result=controller.take_result()
            if result is not None:
                return result
            time.sleep(.005)
        self.fail('Synthetic capture controller did not finish')

    def test_capture_waits_for_worker_foreground_and_only_starts_once(self):
        image=np.full((80,80),127,np.uint8)
        capture=MagicMock(return_value=image)
        controller=CapturePromptController(capture)
        self.assertFalse(controller.start_when_focused(False))
        capture.assert_not_called()
        self.assertTrue(controller.start_when_focused(True))
        self.assertFalse(controller.start_when_focused(True))
        status,value=self.wait_result(controller)
        self.assertEqual(status,'ok')
        self.assertEqual(len(value.tobytes()),6400)
        capture.assert_called_once()

    def test_cancel_before_focus_does_not_call_capture(self):
        capture=MagicMock()
        controller=CapturePromptController(capture);controller.cancel()
        self.assertFalse(controller.start_when_focused(True))
        capture.assert_not_called()

    def test_native_error_is_preserved(self):
        error=sensor.SensorError('Open RAW: HRESULT 0x80070005')
        controller=CapturePromptController(MagicMock(side_effect=error))
        controller.start_when_focused(True)
        status,value=self.wait_result(controller)
        self.assertEqual(status,'error')
        self.assertIs(value,error)

    def test_child_cancel_marker_sets_parent_cancel_event(self):
        process=MagicMock()
        process.communicate.return_value=(b'',b'CAPTURE_CANCELLED: test only')
        process.returncode=1;process.poll.return_value=1
        cancel=threading.Event()
        with patch('src.sensor.subprocess.Popen',return_value=process):
            with self.assertRaisesRegex(sensor.SensorError,'CAPTURE_CANCELLED'):
                sensor.ElanSensor().capture(cancel=cancel)
        self.assertTrue(cancel.is_set())

    def test_stdout_contamination_never_becomes_an_image(self):
        process=MagicMock()
        process.communicate.return_value=(b'log message'+bytes(6400),b'')
        process.returncode=0;process.poll.return_value=0
        with patch('src.sensor.subprocess.Popen',return_value=process):
            with self.assertRaises(sensor.SensorError):
                sensor.ElanSensor().capture()

    @unittest.skipUnless(sensor.os.name=='nt','Windows foreground API bindings')
    def test_focus_check_requires_current_worker_process(self):
        import os
        for pid,expected in ((os.getpid(),True),(os.getpid()+1,False)):
            user=MagicMock();user.GetForegroundWindow.return_value=12
            def read_pid(window,out):
                out._obj.value=pid
                return 1
            user.GetWindowThreadProcessId.side_effect=read_pid
            with patch('src.capture_prompt.ct.WinDLL',return_value=user):
                self.assertIs(foreground_belongs_to_process(),expected)

    @unittest.skipUnless(sensor.os.name=='nt','Windows pythonw binary protocol')
    def test_pythonw_parent_can_receive_exact_binary_worker_output(self):
        pythonw=Path(sys.executable).with_name('pythonw.exe')
        if not pythonw.exists():self.skipTest('pythonw.exe is not installed')
        real_popen=subprocess.Popen
        def harmless_worker(args,**kwargs):
            self.assertEqual(args[0],str(pythonw))
            self.assertIs(kwargs['stdout'],subprocess.PIPE)
            self.assertIs(kwargs['stderr'],subprocess.PIPE)
            return real_popen([str(pythonw),'-c','import sys;sys.stdout.buffer.write(bytes(6400))'],**kwargs)
        with patch('src.sensor.sys.executable',str(pythonw)),patch('src.sensor.subprocess.Popen',side_effect=harmless_worker):
            image=sensor.ElanSensor().capture(timeout=5)
        self.assertEqual(image.shape,(80,80))
        self.assertEqual(image.nbytes,6400)


class CaptureWindowCleanupTests(unittest.TestCase):
    def prompt_mocks(self,stack):
        window=MagicMock();window.winfo_screenwidth.return_value=1280;window.winfo_screenheight.return_value=720
        progress=MagicMock();progress.winfo_exists.return_value=True
        controller=MagicMock();controller.cancelled=False;controller.start_when_focused.return_value=True
        scheduled=[];events=[]
        def after(delay,callback):
            scheduled.append((delay,callback))
            return 'timer-'+str(len(scheduled))
        window.after.side_effect=after
        window.destroy.side_effect=lambda:events.append('destroy')
        progress.stop.side_effect=lambda:events.append('stop')
        stack.enter_context(patch('tkinter.Tk',return_value=window))
        for name in ('Frame','Label','StringVar'):
            stack.enter_context(patch('tkinter.'+name))
        stack.enter_context(patch('tkinter.ttk.Progressbar',return_value=progress))
        button=stack.enter_context(patch('tkinter.ttk.Button'))
        stack.enter_context(patch('src.capture_prompt.CapturePromptController',return_value=controller))
        stack.enter_context(patch('src.capture_prompt.foreground_belongs_to_process',return_value=True))
        return window,controller,progress,button,scheduled,events

    def test_success_stops_progress_and_cancels_pending_focus_timer_before_destroy(self):
        with ExitStack() as stack:
            window,controller,progress,button,scheduled,events=self.prompt_mocks(stack)
            image=np.zeros((80,80),np.uint8);controller.take_result.return_value=('ok',image)
            window.mainloop.side_effect=lambda:next(callback for delay,callback in scheduled if delay==120)()
            self.assertIs(run_capture_prompt(MagicMock(),preview=True),image)
            self.assertLess(events.index('stop'),events.index('destroy'))
            window.after_cancel.assert_any_call('timer-1')
            window.title.assert_called_once_with('KIỂM THỬ GIAO DIỆN — KHÔNG ĐỌC ELAN')

    def test_cancel_stops_progress_and_cancels_all_pending_callbacks(self):
        with ExitStack() as stack:
            window,controller,progress,button,scheduled,events=self.prompt_mocks(stack)
            window.mainloop.side_effect=lambda:button.call_args.kwargs['command']()
            with self.assertRaisesRegex(CapturePromptCancelled,'CAPTURE_CANCELLED'):
                run_capture_prompt(MagicMock(),preview=True)
            self.assertLess(events.index('stop'),events.index('destroy'))
            self.assertEqual(window.after_cancel.call_count,2)
            controller.cancel.assert_called_once()


if __name__=='__main__':
    unittest.main(verbosity=2)

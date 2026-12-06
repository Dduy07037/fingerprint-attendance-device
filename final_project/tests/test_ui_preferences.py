"""Read-only system preference boundary; no Windows setting is changed."""
import ctypes as ct
import unittest
from unittest.mock import Mock, patch
from src.design import system_reduce_motion


class SystemMotionPreferenceTests(unittest.TestCase):
    def query(self, enabled):
        def fake_query(action, parameter, output, flags):
            self.assertEqual((action, parameter, flags), (0x1042, 0, 0))
            ct.cast(output, ct.POINTER(ct.c_int))[0] = enabled
            return 1
        api = Mock(side_effect=fake_query)
        library = Mock(SystemParametersInfoW=api)
        with patch('ctypes.WinDLL', return_value=library):
            result = system_reduce_motion()
        api.assert_called_once()
        return result

    def test_disabled_windows_animations_default_to_reduced_motion(self):
        self.assertTrue(self.query(0))

    def test_enabled_windows_animations_do_not_force_reduced_motion(self):
        self.assertFalse(self.query(1))

    def test_unavailable_query_and_other_platform_fall_back_without_writes(self):
        with patch('ctypes.WinDLL', return_value=Mock(SystemParametersInfoW=Mock(return_value=0))):
            self.assertFalse(system_reduce_motion())
        with patch('ctypes.WinDLL', side_effect=OSError('Unavailable')):
            self.assertFalse(system_reduce_motion())
        with patch('src.design.os.name', 'posix'), patch('ctypes.WinDLL') as library:
            self.assertFalse(system_reduce_motion())
            library.assert_not_called()


if __name__ == '__main__':
    unittest.main()

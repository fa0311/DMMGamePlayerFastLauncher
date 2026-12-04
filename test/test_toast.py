import unittest
from unittest import mock

from lib.toast import InputError, ToastController, error_toast


class Tab:
    def __init__(self):
        self.toast = mock.Mock(spec=ToastController)

    @error_toast
    def invalid_input(self):
        raise InputError("enter a name")

    @error_toast
    def unexpected(self):
        raise RuntimeError("boom")


class TestErrorToast(unittest.TestCase):
    def test_input_error_is_shown_without_a_traceback(self):
        tab = Tab()
        with self.assertNoLogs(level="ERROR"), self.assertRaises(InputError):
            tab.invalid_input()
        tab.toast.error.assert_called_once_with("enter a name")

    def test_unexpected_error_is_shown_and_logged(self):
        tab = Tab()
        with self.assertLogs(level="ERROR") as logs, self.assertRaises(RuntimeError):
            tab.unexpected()
        tab.toast.error.assert_called_once_with("boom")
        self.assertIn("RuntimeError: boom", logs.output[0])


if __name__ == "__main__":
    unittest.main()

import unittest

from utils.formatters import format_duration, format_file_size, format_speed


class FormatterTests(unittest.TestCase):
    def test_file_size_handles_units_and_invalid_values(self):
        self.assertEqual(format_file_size(0), "Unknown size")
        self.assertEqual(format_file_size(512), "512.0 B")
        self.assertEqual(format_file_size(1024), "1.0 KB")
        self.assertEqual(format_file_size(1024**2), "1.0 MB")
        self.assertEqual(format_file_size("bad"), "Unknown size")

    def test_speed_handles_units_and_invalid_values(self):
        self.assertEqual(format_speed(None), "-- KB/s")
        self.assertEqual(format_speed(-1), "-- KB/s")
        self.assertEqual(format_speed(512), "512 B/s")
        self.assertEqual(format_speed(1024), "1.0 KB/s")
        self.assertEqual(format_speed(1024**2), "1.0 MB/s")
        self.assertEqual(format_speed("bad"), "-- KB/s")

    def test_duration_handles_minutes_hours_and_invalid_values(self):
        self.assertEqual(format_duration(0), "Unknown")
        self.assertEqual(format_duration(65), "1:05")
        self.assertEqual(format_duration(3661), "1:01:01")
        self.assertEqual(format_duration("bad"), "Unknown")


if __name__ == "__main__":
    unittest.main()

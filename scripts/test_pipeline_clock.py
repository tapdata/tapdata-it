import unittest
from pipeline_clock import expected, compare

class Clock(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(expected('00:15:00.123456', '+08:00'),'16:15:00.123456')
        self.assertEqual(expected('23:59:59.999999','-03:30'),'03:29:59.999999')
        self.assertEqual(expected('00:15:00.123456',''),'00:15:00.123456')
    def test_precision(self):
        self.assertEqual(compare([[1,'00:15:00.123456','00:15:00.123456','+05:45']],
                                 [[1,'00:15:00.123456','18:30:00']],''),[(1,'ZL')])

    def test_key_set_and_nulls(self):
        source = [(1, None, None, None)]
        self.assertEqual(compare(source, [(1, None, None)], ''), [])
        self.assertEqual(compare(source, [(2, None, None)], ''), [(1, 'row'), (2, 'row')])
        with self.assertRaises(ValueError):
            compare(source * 2, [(1, None, None)], '')
        with self.assertRaises(ValueError):
            compare([], [], '')

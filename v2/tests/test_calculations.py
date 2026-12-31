import unittest
from calculations import storage_panel, check_numeric


class TestMath(unittest.TestCase):
    def test_compound_and_parenthesized_decimal_assignments(self):
        panels=[(['bytes = 50 * 0.5 + 50 * 2','...'],'125 B before metadata'),
                (['q = 8','restored = (q - 0) * 0.1'],'0.8 weight units'),
                (['q = round(0.76 / 0.1)','x = q * 0.1'],'0.8 units'),
                (['q = round(2.5)','x = -q + 3'],'1 units')]
        for lines,result in panels:
            with self.subTest(lines=lines):
                self.assertIsNotNone(check_numeric(dict(lines=lines,result=[result])))
                with self.assertRaises(ValueError):
                    check_numeric(dict(lines=lines,result=['999 units']))
        for bad in ['x = 2 ** 8','x = round(2, 0)','x = a.real','x = 2; y = 3',
                    'x = abs(-2)','x = [2][0]','x = 2 / 0','x = 2 + missing',
                    'x = 50 weights * 2 B/ea']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                check_numeric(dict(lines=[bad],result=['2 units']))

    def setUp(self):
        self.p=storage_panel(count=10**9,bits=16,unit="GB",cue="two",label="Packed elements",claims=["size"])

    def test_displays_and_checks_si_calculation(self):
        self.assertEqual(self.p["result"],["2.0 GB"])
        self.assertEqual(check_numeric(self.p),2)
        self.assertEqual(self.p["lines"][-1],"GB = bytes / 1e9")
        for divisor in ("1_000_000_3","1_000_000_.0","1_000_000_00","0","1e7","10000003"):
            with self.subTest(divisor=divisor),self.assertRaises(ValueError):
                check_numeric(dict(self.p,lines=self.p["lines"][:2]+["GB = bytes / "+divisor]))

    def test_does_not_trust_result_or_run_code(self):
        for bad in ("x = __import__('os')","x = bytes / z","x = bytes / 0"):
            with self.assertRaises(ValueError):
                check_numeric(dict(self.p,lines=self.p["lines"][:2]+[bad]))
        for wrong in ("2.0 GiB","20 GB"):
            with self.assertRaises(ValueError):
                check_numeric(dict(self.p,result=[wrong]))
        self.assertIsNone(check_numeric(dict(lines=["y = detect(x)","..."],result=["Bicycle"])))

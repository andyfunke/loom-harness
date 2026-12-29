import unittest
from lv_holdout import grade


class Blind(unittest.TestCase):
    def test_receipt(self):
        self.assertEqual(grade(0,'0',0,True,True,False),'verified')
        self.assertEqual(grade(None,'0',0,False,True,False),'unverified')
        self.assertEqual(grade(1,'0',0,True,True,False),'wrong recipient')
        self.assertEqual(grade(1,'0',1,True,True,False),'wrong return')

    def test_no_credit_for_guess(self):
        for actual in [10,20]:
            self.assertEqual(grade(actual,str(actual),10,True,True,True),'underdetermined')
        self.assertEqual(grade(None,'',10,False,False,True),'hold')

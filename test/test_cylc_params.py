#!/usr/bin/env python3

'''
 (C) Copyright 2026 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.

Checks of initialize/suites/CylcParams.py, the cylc task parameters for member and lead-time
copies of tasks.  Run from the top directory of the repository:

  python3 test/test_cylc_params.py
'''

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from initialize.suites.CylcParams import CylcParams

def suite(members=3, script=None):
  script = script or (lambda m: '$origin/bin/Forecast.csh "%d" "6" "CyclingFC/{{thisCycleDate}}/mem%03d"' % (m, m))
  runtime = ''.join('''  [[fcst_m%03d]]
    inherit = FCST, BATCH
    script = %s
''' % (m, script(m)) for m in range(1, members+1))
  runtime += ''.join('''  [[obs_get_f%03d]]
    inherit = OBS_GET, BATCH
    script = $origin/bin/GetObs.csh "%d"
''' % (h, h) for h in [0, 6, 12])
  graph = ''.join('''        fcst_m%03d => fcst_post__
''' % m for m in range(1, members+1))
  return '''
[scheduler]
  UTC mode = False

[scheduling]
  [[graph]]
    PT6H = """
'''+graph+'''        obs_get_f012[-PT12H] => fcst_pre__
      """

[runtime]
  [[FCST]]
'''+runtime

class TestCylcParams(unittest.TestCase):

  def test_members_and_lead(self):
    out = CylcParams(suite()).restyle()
    self.assertIn('[task parameters]\n  fh = 0..12..6\n  mem = 1..3\n', out)
    self.assertIn('    mem = _m%(mem)03d', out)
    self.assertIn('[[fcst<mem>]]', out)
    self.assertIn('script = $origin/bin/Forecast.csh "${MEM}" "6" "CyclingFC/{{thisCycleDate}}/mem${MEM_03D}"', out)
    self.assertIn('MEM = %(mem)d', out)
    self.assertIn('MEM_03D = %(mem)03d', out)
    self.assertIn('[[obs_get<fh>]]', out)
    self.assertNotIn('[[fcst_m002]]', out)
    # graph lines covering all members become one; offsets keep the expanded name
    self.assertIn('fcst<mem> => fcst_post__', out)
    self.assertNotIn('fcst_m002 => fcst_post__', out)
    self.assertIn('obs_get_f012[-PT12H] => fcst_pre__', out)

  def test_not_exact(self):
    # member 2 has a different script: no parameter
    def script(m):
      return '$origin/bin/Forecast.csh "%d"' % m if m != 2 else '$origin/bin/Other.csh "2"'
    out = CylcParams(suite(script=script)).restyle()
    self.assertIn('[[fcst_m002]]', out)
    self.assertNotIn('[[fcst<mem>]]', out)

  def test_small_groups(self):
    out = CylcParams(suite(members=2), minGroupSize=3).restyle()
    self.assertIn('[[fcst_m001]]', out)
    self.assertIn('[[obs_get<fh>]]', out)

if __name__ == '__main__':
  unittest.main(verbosity=2)

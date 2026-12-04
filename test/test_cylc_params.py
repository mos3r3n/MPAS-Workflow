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

from initialize.suites.CylcParams import CylcParams, split

def suite(members=3, script=None, alias=True):
  script = script or (lambda m: '$origin/bin/Forecast.csh "%d" "6" "CyclingFC/{{thisCycleDate}}/mem%03d"' % (m, m))
  runtime = ''.join('''  [[Forecast%d]]
    inherit = ForecastExec, BATCH
    script = %s
''' % (m, script(m)) for m in range(1, members+1))
  for h in [0, 6, 12]:
    runtime += '''  [[HofXFC-%dhrExec]]
    inherit = HofXFC
''' % h
    runtime += ''.join('''  [[HofXFC-%dhrExec_%d]]
    inherit = HofXFC-%dhrExec, BATCH
    script = $origin/bin/HofX.csh "%d" "%d"
''' % (h, m, h, h, m) for m in range(1, members+1))
    runtime += '''  [[GetObs-%dhr]]
    inherit = ObservationsFamily, BATCH
    script = $origin/bin/GetObs.csh "%d"
''' % (h, h)
  if alias:
    runtime += '''  [[GetObs]]
    inherit = GetObs-0hr
'''
  graph = ''.join('''        Forecast%d => ForecastPost__
''' % m for m in range(1, members+1))
  return '''
[scheduler]
  UTC mode = False

[scheduling]
  [[graph]]
    PT6H = """
'''+graph+'''        GetObs-12hr[-PT12H] => PreDA__
      """

[runtime]
  [[ForecastExec]]
'''+runtime

class TestCylcParams(unittest.TestCase):

  def test_split(self):
    self.assertEqual(split('Forecast12'), ('Forecast{mem}', {'mem': (12, '%%(%s)d')}))
    self.assertEqual(split('HofXFC-12hrExec_3')[0], 'HofXFC{fh}Exec{mem}')
    self.assertEqual(split('ObsReady__-6hr')[0], 'ObsReady__{fh}')
    self.assertEqual(split('LinkExternalAnalysis-15-3km-6hr')[0], 'LinkExternalAnalysis-15-3km{fh}')
    self.assertEqual(split('LinkExternalAnalysis-120km'), ('LinkExternalAnalysis-120km', {}))
    self.assertEqual(split('InitDA'), ('InitDA', {}))

  def test_members_and_lead(self):
    out = CylcParams(suite()).restyle()
    self.assertIn('[[Forecast<mem>]]', out)
    self.assertIn('script = $origin/bin/Forecast.csh "${MEM}" "6" "CyclingFC/{{thisCycleDate}}/mem${MEM_03D}"', out)
    self.assertIn('MEM = %(mem)d', out)
    self.assertIn('mem = %(mem)d', out)
    self.assertNotIn('[[Forecast2]]', out)
    # a family and its member tasks, both looped over the hours
    self.assertIn('[[HofXFC<fh>Exec]]', out)
    self.assertIn('[[HofXFC<fh>Exec<mem_2>]]', out)
    self.assertIn('inherit = HofXFC<fh>Exec, BATCH', out)
    self.assertIn('fh = -%(fh)dhr', out)
    self.assertIn('mem_2 = _%(mem_2)d', out)
    # GetObs-0hr is the parent of GetObs: written out; the other hours loop
    self.assertIn('[[GetObs-0hr]]', out)
    self.assertIn('[[GetObs-6hr]]', out)        # two hours left: fewer than minGroupSize
    out2 = CylcParams(suite(), minGroupSize=2).restyle()
    self.assertIn('[[GetObs-0hr]]', out2)
    self.assertIn('[[GetObs<fh_2>]]', out2)
    self.assertIn('fh_2 = 6, 12', out2)
    # graph lines covering all members become one; offsets keep the expanded name
    self.assertIn('Forecast<mem> => ForecastPost__', out)
    self.assertNotIn('Forecast2 => ForecastPost__', out)
    self.assertIn('GetObs-12hr[-PT12H] => PreDA__', out)

  def test_not_exact(self):
    def script(m):
      return '$origin/bin/Forecast.csh "%d"' % m if m != 2 else '$origin/bin/Other.csh "2"'
    out = CylcParams(suite(script=script)).restyle()
    self.assertIn('[[Forecast2]]', out)
    self.assertNotIn('[[Forecast<mem>]]', out)

if __name__ == '__main__':
  unittest.main(verbosity=2)

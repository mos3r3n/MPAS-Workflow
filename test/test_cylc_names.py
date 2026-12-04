#!/usr/bin/env python3

'''
 (C) Copyright 2026 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.

Checks of initialize/suites/CylcNames.py, the renaming of tasks and families after the Cylc
style guide.  Run from the top directory of the repository:

  python3 test/test_cylc_names.py
'''

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from initialize.suites.CylcNames import CylcNames, snake, styled

SUITE = '''
[scheduling]
  [[queues]]
    [[[LinkExternalAnalyses]]]
      members = LinkExternalAnalyses
      limit = 1
  [[graph]]
    # da
    +PT6H/PT6H = """
        ForecastFinished__[-PT6H] => PreDA__
        PreDA__ => InitDA
        InitDA:succeed-all => DAExec
        EnKFObserver => EnKFSolver
        LinkExternalAnalysis-120km => ExternalAnalysisReady__ => PreDA__
      """

[runtime]
  [[root]]
  [[BATCH]]
  [[PlaceHolder]]
  [[LinkExternalAnalyses]]
  [[LinkExternalAnalysis-120km]]
    inherit = LinkExternalAnalyses, BATCH
    script = $origin/bin/LinkExternalAnalysis.csh
  [[ExternalAnalysisReady__]]
    inherit = PlaceHolder
  [[ForecastFinished__]]
    inherit = PlaceHolder
  [[PreDA__]]
    inherit = PlaceHolder
  [[InitDA]]
  [[InitEnKF]]
    inherit = InitDA, BATCH
  [[DAExec]]
  [[EnKFObserver]]
    inherit = DAExec, BATCH
    script = $origin/bin/EnKF.csh OMB
  [[EnKFSolver]]
    inherit = DAExec, BATCH
'''

class TestCylcNames(unittest.TestCase):

  def test_snake(self):
    for name, out in [
      ('EnKFObserver', 'enkf_observer'),
      ('HofXFC-12hrExec', 'hofx_fc-12hr_exec'),
      ('ObsReady__-0hr', 'obs_ready__-0hr'),
      ('ExternalAnalysisToMPAS-120km-0hr', 'external_analysis_to_mpas-120km-0hr'),
      ('GetERA5AnalysisFromGDEX', 'get_era5_analysis_from_gdex'),
      ('HofXBG-0hrExec_MEAN', 'hofx_bg-0hr_exec_mean'),
      ('InitInitIC', 'init_init_ic'),
      ('LinkExternalAnalysis-15-3km', 'link_external_analysis-15-3km'),
      ('PlaceHolder', 'placeholder'),
      ('Forecast_1', 'forecast_1'),
    ]:
      self.assertEqual(snake(name), out, name)
    self.assertEqual(styled('ForecastFamily', True), 'FORECAST_FAMILY')
    self.assertEqual(styled('root', True), 'root')

  def test_restyle(self):
    c = CylcNames(SUITE)
    self.assertEqual(c.families, {'LinkExternalAnalyses', 'BATCH', 'PlaceHolder', 'InitDA', 'DAExec'})
    out = c.restyle()
    for text in [
      '[[[LINK_EXTERNAL_ANALYSES]]]', 'members = LINK_EXTERNAL_ANALYSES',
      'forecast_finished__[-PT6H] => pre_da__', 'INIT_DA:succeed-all => DA_EXEC',
      'enkf_observer => enkf_solver', 'link_external_analysis-120km => external_analysis_ready__',
      '[[link_external_analysis-120km]]', 'inherit = LINK_EXTERNAL_ANALYSES, BATCH',
      'inherit = PLACEHOLDER', '[[enkf_observer]]', 'inherit = DA_EXEC, BATCH',
      '+PT6H/PT6H = """', '# da', '[[root]]',
      # scripts are not renamed
      'script = $origin/bin/LinkExternalAnalysis.csh', 'script = $origin/bin/EnKF.csh OMB',
    ]:
      self.assertIn(text, out)
    self.assertNotIn('EnKFObserver', out)

  def test_collision(self):
    with self.assertRaises(AssertionError):
      CylcNames('[runtime]\n  [[HofXFC]]\n  [[HofxFc]]\n')

if __name__ == '__main__':
  unittest.main(verbosity=2)

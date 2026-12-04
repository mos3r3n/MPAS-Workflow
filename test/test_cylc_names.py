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

from initialize.suites.CylcNames import CylcNames, snake, short, styled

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
    for name, out in [
      ('ForecastFamily', 'fcst_family'),
      ('InitDA', 'da_init'),
      ('PreDA__', 'da_pre__'),
      ('DAExec', 'da_exec'),
      ('Forecast12', 'fcst_m012'),
      ('Variational3', 'var_m003'),
      ('HofXFC-12hrExec_3', 'hofx_fc_f012_exec_m003'),
      ('InitHofXBG-0hr00', 'hofx_bg_f000_init_det'),
      ('VerifyObsBG-0hrExec_MEAN', 'verif_obs_bg_f000_exec_mean'),
      ('ObsReady__-12hr', 'obs_ready_f012__'),
      ('GetObs-6hr', 'obs_get_f006'),
      ('LinkExternalAnalysis-15-3km-6hr', 'ext_ana_link_15-3km_f006'),
      ('GetERA5AnalysisFromGDEX-24hr', 'ext_ana_get_era5_gdex_f024'),
      ('InitInitIC', 'ic_init'),
      ('InitICExec', 'ic_exec'),
      ('EnKFObserver', 'enkf_observer'),
      ('InitEnKF', 'enkf_init'),
      ('SingleBatch', 'batch_single'),
    ]:
      self.assertEqual(short(name), out, name)
    self.assertEqual(styled('ForecastFamily', True), 'FCST_FAMILY')
    self.assertEqual(styled('root', True), 'root')
    self.assertEqual(styled('BATCH', True), 'BATCH')

  def test_restyle(self):
    c = CylcNames(SUITE)
    self.assertEqual(c.families, {'LinkExternalAnalyses', 'BATCH', 'PlaceHolder', 'InitDA', 'DAExec'})
    out = c.restyle()
    for text in [
      '[[[EXT_ANA_LINK]]]', 'members = EXT_ANA_LINK',
      'fcst_finished__[-PT6H] => da_pre__', 'DA_INIT:succeed-all => DA_EXEC',
      'enkf_observer => enkf_solver', 'ext_ana_link_120km => ext_ana_ready__',
      '[[ext_ana_link_120km]]', 'inherit = EXT_ANA_LINK, BATCH',
      'inherit = PLACEHOLDER', '[[enkf_observer]]', 'inherit = DA_EXEC, BATCH',
      '+PT6H/PT6H = """', '# da', '[[root]]',
      # scripts are not renamed
      'script = $origin/bin/LinkExternalAnalysis.csh', 'script = $origin/bin/EnKF.csh OMB',
    ]:
      self.assertIn(text, out)
    self.assertNotIn('EnKFObserver', out)

  def test_collision(self):
    with self.assertRaises(AssertionError):
      CylcNames('\n[runtime]\n  [[HofXFC]]\n  [[HofxFc]]\n')

  def test_family_like_task(self):
    c = CylcNames('\n[runtime]\n  [[UngribExternalAnalyses]]\n  [[UngribExternalAnalysis]]\n'
                  '    inherit = UngribExternalAnalyses\n')
    self.assertEqual(c.map['UngribExternalAnalyses'], 'EXT_ANA_UNGRIB_FAMILY')
    self.assertEqual(c.map['UngribExternalAnalysis'], 'ext_ana_ungrib')

if __name__ == '__main__':
  unittest.main(verbosity=2)

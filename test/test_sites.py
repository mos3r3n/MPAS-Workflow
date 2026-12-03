#!/usr/bin/env python3

'''
 (C) Copyright 2026 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.

Checks of the site layer (initialize/framework/Site.py, sites/): site lookup, the site search
path (MPAS_WORKFLOW_SITE_DIR), and the Task classes built from the scheduler settings.  Run from
the top directory of the repository:

  python3 test/test_sites.py
'''

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from initialize.framework.Site import Site, currentSite, siteName
from initialize.config.Task import TaskLookup, SitePBSPro

EXTERNAL = '''
site:
  suite file: flow.cylc
  scratch: /tmp/scratch
  cylc:
    module script: /etc/profile.d/modules.sh
    conda environment: $MY_CYLC_ENV
  scheduler:
    type: pbspro
    max processors per node: 192
    max memory per node: 691GB
    queues: [normal, long]
  hpc:
    CriticalQueue: [normal, [normal, long]]
    SingleProcQueue: [normal, [normal]]
  build:
    mpas bundle: /path/to/bundle
'''

class TestSites(unittest.TestCase):

  def setUp(self):
    self._env = dict(os.environ)

  def tearDown(self):
    os.environ.clear()
    os.environ.update(self._env)

  def test_builtin_sites(self):
    for name in ['derecho', 'cheyenne']:
      site = Site(name)
      self.assertEqual(site.directory.name, name)
      self.assertTrue(site['scratch'].startswith('/glade'))
      self.assertEqual(TaskLookup[name].name, name)
      self.assertTrue(issubclass(TaskLookup[name], SitePBSPro))
    self.assertEqual(TaskLookup['derecho'].maxProcPerNode, 128)
    self.assertEqual(TaskLookup['derecho'].maxMemPerNode, '235GB')
    self.assertEqual(TaskLookup['derecho'].queues[0], 'main')
    self.assertEqual(TaskLookup['cheyenne'].maxProcPerNode, 36)
    self.assertIsNone(TaskLookup['cheyenne'].queues)

  def test_site_name(self):
    os.environ.pop('MPAS_WORKFLOW_SITE', None)
    os.environ['NCAR_HOST'] = 'derecho'
    self.assertEqual(siteName(), 'derecho')
    os.environ['MPAS_WORKFLOW_SITE'] = 'cheyenne'
    self.assertEqual(siteName(), 'cheyenne')
    self.assertEqual(currentSite().name, 'cheyenne')

  def test_external_site(self):
    with tempfile.TemporaryDirectory() as d:
      (Path(d) / 'mysite').mkdir()
      (Path(d) / 'mysite' / 'site.yaml').write_text(EXTERNAL)
      os.environ['MPAS_WORKFLOW_SITE'] = 'mysite'
      os.environ['MPAS_WORKFLOW_SITE_DIR'] = '/does/not/exist:' + d
      site = currentSite()
      self.assertEqual(site.directory, Path(d) / 'mysite')
      self.assertEqual(site['scheduler.max memory per node'], '691GB')
      self.assertEqual(site.variablesWithDefaults('hpc')['CriticalQueue'],
                       ['normal', str, ['normal', 'long']])
      self.assertEqual(site.variablesWithDefaults('build')['mpas bundle'], ['/path/to/bundle', str])
      task = TaskLookup['mysite']
      self.assertEqual(task.maxProcPerNode, 192)
      self.assertEqual(task.queues, ['normal', 'long'])

  def test_external_site_overrides_builtin(self):
    with tempfile.TemporaryDirectory() as d:
      (Path(d) / 'derecho').mkdir()
      (Path(d) / 'derecho' / 'site.yaml').write_text(EXTERNAL)
      os.environ['MPAS_WORKFLOW_SITE_DIR'] = d
      self.assertEqual(Site('derecho')['scratch'], '/tmp/scratch')

  def test_unknown_site(self):
    os.environ.pop('MPAS_WORKFLOW_SITE_DIR', None)
    with self.assertRaises(AssertionError):
      Site('nosuchsite')
    self.assertFalse('nosuchsite' in TaskLookup)

if __name__ == '__main__':
  unittest.main(verbosity=2)

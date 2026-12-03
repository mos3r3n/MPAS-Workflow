#!/usr/bin/env python3

'''
 (C) Copyright 2026 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.
'''

import os
from pathlib import Path

import yaml

'''
Site: the machine-specific settings of the workflow, read from sites/<site>/site.yaml

The site is named by the MPAS_WORKFLOW_SITE environment variable, or else by NCAR_HOST.  Its
directory is looked up first in each directory of MPAS_WORKFLOW_SITE_DIR (':'-separated), then in
the sites/ directory of this repository, so that a site can be kept in a separate repository.
'''

repoSitesDir = Path(__file__).resolve().parents[2] / 'sites'

def siteName():
  name = os.getenv('MPAS_WORKFLOW_SITE')
  if name is None or name == '':
    name = os.getenv('NCAR_HOST')
  return name

def searchPath():
  dirs = []
  extra = os.getenv('MPAS_WORKFLOW_SITE_DIR')
  if extra is not None:
    dirs += [Path(d) for d in extra.split(':') if d != '']
  dirs.append(repoSitesDir)
  return dirs

class Site():
  def __init__(self, name:str):
    self.name = name
    self.directory = None
    for d in searchPath():
      if (d / name / 'site.yaml').is_file():
        self.directory = d / name
        break
    assert self.directory is not None, ('Site: no site.yaml for site ('+str(name)+') in '
      +', '.join(str(d) for d in searchPath())
      +'; set MPAS_WORKFLOW_SITE (or NCAR_HOST) and MPAS_WORKFLOW_SITE_DIR')
    with open(self.directory / 'site.yaml') as f:
      self._table = (yaml.load(f, Loader=yaml.FullLoader) or {}).get('site', {})

  def get(self, key:str, default=None):
    '''
    nested value by '.'-separated key; keys may contain spaces, e.g., 'scheduler.max memory per node'
    '''
    v = self._table
    for k in key.split('.'):
      if not isinstance(v, dict) or k not in v:
        return default
      v = v[k]
    return v

  def __getitem__(self, key:str):
    v = self.get(key)
    assert v is not None, ('Site('+self.name+'): '+key+' is not given in '+str(self.directory/'site.yaml'))
    return v

  def variablesWithDefaults(self, section:str):
    '''
    section defaults as Component.variablesWithDefaults entries: a value, or [value, options]
    '''
    out = {}
    for key, v in self.get(section, {}).items():
      if isinstance(v, list) and len(v) == 2 and isinstance(v[1], list):
        out[key] = [v[0], str, v[1]]
      else:
        out[key] = [v, type(v)]
    return out

_site = None

def currentSite():
  '''
  the Site of this run, read once
  '''
  global _site
  name = siteName()
  if _site is None or _site.name != name:
    _site = Site(name)
  return _site

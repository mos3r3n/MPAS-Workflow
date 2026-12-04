#!/usr/bin/env python3

'''
 (C) Copyright 2026 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.
'''

import re

'''
CylcNames: rename the task and family names of a generated suite file after the Cylc style guide
(https://cylc.github.io/cylc-doc/stable/html/workflow-design-guide/style-guide.html):
UPPERCASE family names and lowercase task names, the most general word first, short words, and
underscores between words, e.g.,

  ForecastFamily             -> FCST_FAMILY                  (family)
  InitDA, DAExec             -> DA_INIT, DA_EXEC             (families)
  PreDA__                    -> da_pre__                     (placeholder task)
  Forecast12                 -> fcst_m012                    (member 12)
  HofXFC-12hrExec_3          -> hofx_fc_f012_exec_m003       (12 hours, member 3)
  LinkExternalAnalysis-60km-6hr -> ext_ana_link_60km_f006
  VerifyObsBG-0hrExec_MEAN   -> verif_obs_bg_f000_exec_mean

The workflow components keep their names; the suite file is renamed as a whole when it is
written (workflow.cylc names: style).  A namespace is a family when it is inherited by another
namespace of the same suite file.  Names are replaced only where cylc reads namespace names:
[runtime] section headings, inherit, the graph, and the names and members of queues.
'''

# words that are kept together; longest first at each position
words = sorted([
  'PlaceHolder', 'HofX', 'EnKF', 'ERA5', 'GDEX', 'GDAS', 'GEFS', 'GFS', 'FTP', 'IODA', 'MPAS', 'RTPP', 'SACA',
  'OMA', 'OMB', 'IAU', 'IC', 'DA', 'FC', 'BG', 'MEAN', 'BATCH', 'VarBC',
], key=len, reverse=True)

token = re.compile(r'\d+[a-z]*|[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|[A-Z]+|.')

def words_of(chunk:str):
  '''
  split a CamelCase chunk into words, e.g., HofXFCExec -> HofX, FC, Exec
  '''
  out = []
  i = 0
  while i < len(chunk):
    for w in words:
      if chunk.startswith(w, i):
        out.append(w)
        i += len(w)
        break
    else:
      m = token.match(chunk, i)
      out.append(m.group(0))
      i = m.end()
  return out

def snake(name:str):
  '''
  lowercase snake_case form of name; '-' and '_' runs are kept as they are
  '''
  parts = re.split(r'([_\-]+)', name)
  out = ''
  for p in parts:
    if p == '' or re.fullmatch(r'[_\-]+', p):
      out += p
    else:
      out += '_'.join(words_of(p)).lower()
  return out

# general-first short stems, after the style guide: the most general component first, and
# short forms (fcst for forecast); other stems are written in snake_case
stems = {
  'Forecast': 'fcst',
  'ColdForecast': 'fcst_cold',
  'ExtendedForecast': 'fcst_ext',
  'ExtendedMeanFC': 'fcst_ext_mean',
  'ForecastSACA': 'fcst_saca',
  'FirstBackground': 'bg_first',
  'LinkWarmStartBackgrounds': 'bg_link_warm_start',
  'MeanBackground': 'bg_mean',
  'MeanAnalysis': 'an_mean',
  'Variational': 'var',
  'Variationals': 'var',
  'ConcatVariational': 'var_concat',
  'EDA': 'eda',
  'VariationalBlending': 'var_blending',
  'InitIC': 'ic',
  'Observations': 'obs',
  'GetObs': 'obs_get',
  'ObsToIODA': 'obs_to_ioda',
  'ObsReady': 'obs_ready',
  'ConvertObs': 'obs_convert',
  'ExternalAnalyses': 'ext_ana',
  'ExternalAnalysis': 'ext_ana',
  'GetExternalAnalyses': 'ext_ana_get',
  'LinkExternalAnalyses': 'ext_ana_link',
  'LinkExternalAnalysis': 'ext_ana_link',
  'LinkUngribbedExternalAnalysis': 'ext_ana_link_ungribbed',
  'UngribExternalAnalyses': 'ext_ana_ungrib',
  'UngribExternalAnalysis': 'ext_ana_ungrib',
  'ConvertExternalAnalyses': 'ext_ana_convert',
  'ExternalAnalysisToMPAS': 'ext_ana_to_mpas',
  'ExternalAnalysisReady': 'ext_ana_ready',
  'GetGFSAnalysisFromFTP': 'ext_ana_get_gfs_ftp',
  'GetGFSAnalysisFromGDEX': 'ext_ana_get_gfs_gdex',
  'GetGDASAnalysisFromFTP': 'ext_ana_get_gdas_ftp',
  'GetERA5AnalysisFromGDEX': 'ext_ana_get_era5_gdex',
  'ConcatHofXBG': 'hofx_bg_concat',
  'ConcatHofXFC': 'hofx_fc_concat',
  'VerifyObsBG': 'verif_obs_bg',
  'VerifyObsDA': 'verif_obs_da',
  'VerifyObsFC': 'verif_obs_fc',
  'VerifyModelBG': 'verif_model_bg',
  'VerifyModelFC': 'verif_model_fc',
  'SingleBatch': 'batch_single',
  'PlaceHolder': 'placeholder',
}

def parse(name:str):
  '''
  split a workflow name into prefix (Pre, Init), stem, mesh, lead (hours), phase (Exec, Post,
  Finished, Family), marker (__) and member (number, MEAN, or 00 for deterministic), e.g.,
    InitHofXFC-12hr_3 -> Init, HofXFC, None, 12, None, '', '3'
    LinkExternalAnalysis-15-3km-6hr -> None, LinkExternalAnalysis, 15-3km, 6, None, '', None
  '''
  rest = name
  member = None
  m = re.search(r'_(\d+|MEAN)$', rest)
  if m is None:
    m = re.search(r'(?<=[A-Za-z])(00|[1-9]\d*)$', rest)
  if m is not None and not re.search(r'(km|km-[A-Z]+|hr)$', rest):
    member = m.group(1)
    rest = rest[:m.start()]
  lead = None
  m = re.search(r'-(\d+)hr$', rest)
  if m is not None:
    lead = int(m.group(1))
    rest = rest[:m.start()]
  marker = ''
  if rest.endswith('__'):
    marker = '__'
    rest = rest[:-2]
  phase = None
  m = re.search(r'(?<=[A-Za-z0-9])(Exec|Post|Finished|Family)$', rest)
  if m is not None:
    phase = m.group(1)
    rest = rest[:m.start()]
  if lead is None:
    m = re.search(r'-(\d+)hr$', rest)
    if m is not None:
      lead = int(m.group(1))
      rest = rest[:m.start()]
  mesh = None
  # mesh, e.g., 120km, 15-3km, R3km-SG, R3-1km-SG, R1p5km-SG
  m = re.search(r'-([A-Z]?\d+(?:p\d+)?(?:-\d+(?:p\d+)?)?km(?:-[A-Z]+)?)$', rest)
  if m is not None:
    mesh = m.group(1).lower()
    rest = rest[:m.start()]
  prefix = None
  m = re.match(r'(Pre|Init)(?=[A-Z])', rest)
  if m is not None and rest != 'InitIC':
    prefix = m.group(1)
    rest = rest[m.end():]
  return prefix, rest, mesh, lead, phase, marker, member

def short(name:str):
  '''
  general-first short lowercase name:
    <stem>[_<mesh>][_f<lead>][_pre|_init][_exec|_post|_finished|_family][__][_m<member>|_mean|_det]
  '''
  if name in ['root', 'BATCH']:
    return name.lower()
  prefix, stem, mesh, lead, phase, marker, member = parse(name)
  parts = [stems.get(stem, snake(stem))]
  if mesh is not None:
    parts.append(mesh)
  if lead is not None:
    parts.append('f%03d' % lead)
  if prefix is not None:
    parts.append(prefix.lower())
  if phase is not None:
    parts.append(phase.lower())
  out = '_'.join(parts) + marker
  if member == 'MEAN':
    out += '_mean'
  elif member == '00':
    out += '_det'
  elif member is not None:
    out += '_m%03d' % int(member)
  return out

def styled(name:str, family:bool):
  if name == 'root':
    return name
  s = short(name)
  return s.upper() if family else s

class CylcNames():
  def __init__(self, suite:str):
    self.suite = suite
    head, sep, runtime = suite.partition('\n[runtime]')
    assert sep != '', 'CylcNames: no [runtime] section'
    self._head = head
    self._runtime = sep + runtime

    # namespaces and families
    self.namespaces = re.findall(r'(?m)^ *\[\[([^\[\]]+)\]\] *$', self._runtime)
    families = set()
    for m in re.finditer(r'(?m)^ *inherit *= *(.+?) *$', self._runtime):
      families |= {p.strip() for p in m.group(1).split(',')}
    families.discard('root')
    self.families = families

    self.map = {}
    for n in set(self.namespaces) | families:
      self.map[n] = styled(n, n in families)

    # a family named like a task, apart from case, gets a _FAMILY suffix, e.g., the family
    # UngribExternalAnalyses of the task UngribExternalAnalysis
    lower = {}
    for n, s in self.map.items():
      lower.setdefault(s.lower(), []).append(n)
    for k, ns in lower.items():
      if len(ns) > 1:
        for n in ns:
          if n in families and not self.map[n].endswith('_FAMILY'):
            self.map[n] += '_FAMILY'

    # two names must not become one, also apart from case
    seen = {}
    for n, s in sorted(self.map.items()):
      assert s.lower() not in seen, ('CylcNames: '+n+' and '+seen[s.lower()]+' would both be named '+s)
      seen[s.lower()] = n

  def _replace(self, text:str):
    '''
    replace whole namespace names in graph or list text; names may contain '-'
    '''
    return re.sub(r'(?<![\w\-])[A-Za-z][\w\-]*',
                  lambda m: self.map.get(m.group(0), m.group(0)), text)

  def restyle(self):
    # [scheduling]: queue names and members, and the graph
    head = self._head
    i = head.find('[[queues]]')
    j = head.find('[[graph]]')
    if i >= 0:
      k = j if j > i else len(head)
      queues = head[i:k]
      queues = re.sub(r'(?m)^( *\[\[\[)([^\[\]]+)(\]\]\])',
                      lambda m: m.group(1)+self.map.get(m.group(2), m.group(2))+m.group(3), queues)
      queues = re.sub(r'(?m)^( *members *= *)(.+)$',
                      lambda m: m.group(1)+self._replace(m.group(2)), queues)
      head = head[:i] + queues + head[k:]
      j = head.find('[[graph]]')
    if j >= 0:
      head = head[:j] + self._graph(head[j:])

    # [runtime]: section headings and inherit
    runtime = re.sub(r'(?m)^( *\[\[)([^\[\]]+)(\]\] *)$',
                     lambda m: m.group(1)+self.map.get(m.group(2), m.group(2))+m.group(3), self._runtime)
    runtime = re.sub(r'(?m)^( *inherit *= *)(.+?)( *)$',
                     lambda m: m.group(1)+', '.join(self.map.get(p.strip(), p.strip())
                                                    for p in m.group(2).split(','))+m.group(3), runtime)
    return head + runtime

  def _graph(self, graph:str):
    '''
    rename names in the graph strings; the recurrence keys (e.g., R1, PT6H, T00) are kept
    '''
    out = []
    for line in graph.split('\n'):
      key = re.match(r'^( *)([^=\n]*?)( *= *""")(.*)$', line)
      if key is not None:
        out.append(key.group(1)+key.group(2)+key.group(3)+self._replace(key.group(4)))
      elif line.strip().startswith('#') or line.strip().startswith('['):
        out.append(line)
      else:
        out.append(self._replace(line))
    return '\n'.join(out)

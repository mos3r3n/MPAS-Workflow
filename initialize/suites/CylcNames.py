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
UPPERCASE family names and lowercase task names, words separated by underscores, e.g.,

  ForecastFamily         -> FORECAST_FAMILY       (family)
  EnKFObserver           -> enkf_observer         (task)
  HofXFC-12hrExec        -> HOFX_FC-12HR_EXEC     (family) / hofx_fc-12hr_exec (task)
  ObsReady__-0hr         -> obs_ready__-0hr       (marker task)
  PlaceHolder            -> PLACEHOLDER           (family)

The workflow components keep their names; the suite file is renamed as a whole when it is
written (workflow.cylc names: style).  A namespace is a family when it is inherited by another
namespace of the same suite file.  Names are replaced only where cylc reads namespace names:
[runtime] section headings, inherit, the graph, and the members of queues.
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

def styled(name:str, family:bool):
  if name == 'root':
    return name
  s = snake(name)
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

    # two names must not become one
    seen = {}
    for n, s in sorted(self.map.items()):
      assert s not in seen, ('CylcNames: '+n+' and '+seen[s]+' would both be named '+s)
      seen[s] = n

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

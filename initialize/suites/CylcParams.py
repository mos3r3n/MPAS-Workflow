#!/usr/bin/env python3

'''
 (C) Copyright 2026 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.
'''

import itertools
import re

'''
CylcParams: replace the per-member and per-lead-time copies of tasks in a generated suite file
(after CylcNames) by cylc task parameters, e.g., the 80 sections

  [[fcst_m001]]                     [[fcst<mem>]]
    inherit = FCST, BATCH             inherit = FCST, BATCH
    script = $origin/bin/Forecast.csh "1" ... "CyclingFC/{{thisCycleDate}}/mem001"
  ...                         ->      script = $origin/bin/Forecast.csh "${MEM}" ... "CyclingFC/{{thisCycleDate}}/mem${MEM_03D}"
  [[fcst_m080]]                       [[[environment]]]
    ...                                 MEM = %(mem)d
                                        MEM_03D = %(mem)03d

with
  [task parameters]
    mem = 1..80
    [[templates]]
      mem = _m%(mem)03d

Task names keep their values: <mem> is _m001, _m002, ... and <fh> (lead or offset hours) is
_f000, _f006, ....  Only lowercase (task) names are parameterized; families keep their names.

A group of sections becomes one parameterized section only when that section gives back every
original section exactly: the sections must be the same apart from numbers, and every number that
differs must be the member or lead value of its section, written in a script line.  Graph lines
are merged when they cover every parameter value; others, e.g., lines with cycle offsets that
depend on the lead time, keep the expanded names, which cylc accepts.
'''

dims = {
  # dimension: (name pattern, parameter base name, cylc template, env variable base name)
  'mem': (r'_m(\d{3})(?=_|$)', 'mem', '_m%%(%s)03d', 'MEM'),
  'fh': (r'_f(\d{3})(?=_|$)', 'fh', '_f%%(%s)03d', 'FH'),
}
formats = ['%03d', '%d']
scriptKeys = r'^\s*(script|pre-script|post-script|env-script)\s*='

class CylcParams():
  def __init__(self, suite:str, minGroupSize:int=3):
    self.suite = suite
    self.minGroupSize = minGroupSize

  @staticmethod
  def _key(name:str):
    '''
    name with its member and lead values taken out, e.g., hofx_fc_f012_exec_m003 ->
    (hofx_fc{fh}_exec{mem}, {'fh': 12, 'mem': 3})
    '''
    values = {}
    key = name
    if name != name.lower():
      return key, values
    for d, (pattern, _, _, _) in dims.items():
      m = list(re.finditer(pattern, key))
      if len(m) == 1:
        values[d] = int(m[0].group(1))
        key = key[:m[0].start()] + '{'+d+'}' + key[m[0].end():]
    return key, values

  def restyle(self):
    head, sep, runtime = self.suite.partition('\n[runtime]\n')
    if sep == '':
      return self.suite

    # split runtime into sections of top-level namespaces
    parts = re.split(r'(?m)^(?=  \[\[[^\[\]]+\]\] *$)', runtime)
    preamble, sections = parts[0], parts[1:]
    named = []
    for text in sections:
      name = re.match(r'  \[\[([^\[\]]+)\]\]', text).group(1)
      named.append((name, text))

    # groups of sections by name key
    groups = {}
    for i, (name, text) in enumerate(named):
      key, values = self._key(name)
      if len(values) > 0:
        groups.setdefault(key, []).append((i, values, text))

    # parameters by value set, e.g., mem = 1..80 is shared by all groups of 80 members
    params = {}     # (dim, values) -> parameter name
    collapsed = {}  # section index -> replacement text ('' for removed copies)
    renamed = {}    # expanded name -> (key, values) for the graph
    for key, members in groups.items():
      result = self._collapse(key, members, params)
      if result is None:
        continue
      text, pnames, pkey = result
      first = True
      for i, values, _ in members:
        collapsed[i] = text if first else ''
        first = False
        renamed[named[i][0]] = (pkey, {d: v for d, v in values.items() if d in pnames}, pnames)

    if len(collapsed) == 0:
      return self.suite

    runtime = preamble + ''.join(collapsed.get(i, t) for i, (n, t) in enumerate(named))
    self.paramValues = {p: list(values) for (d, values), p in params.items()}
    head = self._graph(head, renamed)

    # [task parameters]
    lines = ['[task parameters]']
    for (d, values), p in sorted(params.items(), key=lambda x: x[1]):
      lines.append('  '+p+' = '+self._values(values))
    lines.append('  [[templates]]')
    for (d, values), p in sorted(params.items(), key=lambda x: x[1]):
      lines.append('    '+p+' = '+(dims[d][2] % p))
    block = '\n'.join(lines)+'\n\n'
    i = head.find('[scheduler]')
    if i < 0:
      i = head.find('[scheduling]')
    head = head[:i] + block + head[i:]
    return head + sep + runtime

  @staticmethod
  def _values(values):
    v = sorted(values)
    if len(v) > 2 and v == list(range(v[0], v[-1]+1)):
      return str(v[0])+'..'+str(v[-1])
    step = v[1]-v[0] if len(v) > 1 else 0
    if len(v) > 2 and step > 0 and v == list(range(v[0], v[-1]+1, step)):
      return str(v[0])+'..'+str(v[-1])+'..'+str(step)
    return ', '.join(str(x) for x in v)

  def _collapse(self, key, members, params):
    '''
    one parameterized section for a group, or None
    '''
    if len(members) < self.minGroupSize:
      return None
    ds = sorted(members[0][1].keys())
    if any(sorted(v.keys()) != ds for _, v, _ in members):
      return None

    # dimensions with a single value keep it in the name, e.g., verif_obs_da_f000_exec<mem>
    for d in list(ds):
      vs = {v[d] for _, v, _ in members}
      if len(vs) == 1:
        key = key.replace('{'+d+'}', '_'+d[0]+'%03d' % vs.pop())
        ds.remove(d)
    if len(ds) == 0:
      return None

    # every combination of values must be present
    valueSets = {d: sorted({v[d] for _, v, _ in members}) for d in ds}
    combos = {tuple(v[d] for d in ds) for _, v, _ in members}
    if len(combos) != len(members) or combos != set(itertools.product(*[valueSets[d] for d in ds])):
      return None

    # align the numbers of the sections, without the heading
    split = [re.split(r'(\d+)', t.split('\n', 1)[1] if '\n' in t else '') for _, _, t in members]
    n = len(split[0])
    if any(len(s) != n for s in split):
      return None
    for j in range(0, n, 2):
      if any(s[j] != split[0][j] for s in split):
        return None

    # parameter names; groups with the same values share a parameter
    pnames = {}
    for d in ds:
      k = (d, tuple(valueSets[d]))
      if k not in params:
        base = dims[d][1]
        used = [p for (dd, _), p in params.items() if dd == d]
        params[k] = base if len(used) == 0 else base+'_'+str(len(used)+1)
      pnames[d] = params[k]

    body = list(split[0])
    env = {}
    for j in range(1, n, 2):
      vals = [s[j] for s in split]
      if all(v == vals[0] for v in vals):
        continue
      found = None
      for d in ds:
        for f in formats:
          if all(s[j] == f % v[d] for s, (_, v, _) in zip(split, members)):
            found = (d, f)
            break
        if found is not None:
          break
      if found is None:
        return None
      # only in script lines
      lineStart = ''.join(body[:j]).rsplit('\n', 1)[-1]
      if re.match(scriptKeys, lineStart) is None:
        return None
      d, f = found
      var = dims[d][3] + ('' if pnames[d] == dims[d][1] else pnames[d][len(dims[d][1]):].upper())
      var += '_03D' if f == '%03d' else ''
      env[var] = f.replace('%', '%('+pnames[d]+')')
      body[j] = '${'+var+'}'

    name = key
    for d in ds:
      name = name.replace('{'+d+'}', '<'+pnames[d]+'>')
    name = name.replace('><', ',')
    text = '  [['+name+']]\n'+''.join(body)
    if len(env) > 0:
      text = text.rstrip('\n')+'\n    [[[environment]]]\n' \
        +''.join('      '+k+' = '+v+'\n' for k, v in sorted(env.items()))
    return text, pnames, key

  def _graph(self, head, renamed):
    '''
    merge graph lines that differ only by the values of parameterized tasks
    '''
    g = head.find('[[graph]]')
    if g < 0:
      return head
    graph = head[g:].split('\n')
    pattern = re.compile(r'(?<![\w\-])[a-z][\w\-]*')

    def template(line):
      combo = {}
      ok = [True]
      def sub(m):
        nm = m.group(0)
        if nm not in renamed:
          return nm
        key, values, pnames = renamed[nm]
        out = key
        for d, v in values.items():
          p = pnames[d]
          if combo.get(p, v) != v:
            ok[0] = False
          combo[p] = v
          out = out.replace('{'+d+'}', '<'+p+'>')
        return out.replace('><', ',')
      t = pattern.sub(sub, line)
      return (t, combo) if ok[0] and len(combo) > 0 else (None, None)

    templ = {}
    for i, line in enumerate(graph):
      if line.strip().startswith('#') or '"""' in line:
        continue
      t, combo = template(line)
      if t is not None:
        templ.setdefault(t, []).append((i, combo))

    drop = set()
    for t, lines in templ.items():
      ps = sorted(lines[0][1].keys())
      sets = {p: sorted({c[p] for _, c in lines}) for p in ps}
      full = set(itertools.product(*[sets[p] for p in ps]))
      got = {tuple(c[p] for p in ps) for _, c in lines}
      # the parameter values must be all of the parameter's values
      allValues = all(sorted(self.paramValues[p]) == sets[p] for p in ps)
      if allValues and got == full and len(got) == len(lines):
        graph[lines[0][0]] = t
        drop |= {i for i, _ in lines[1:]}
    graph = [l for i, l in enumerate(graph) if i not in drop]
    return head[:g] + '\n'.join(graph)

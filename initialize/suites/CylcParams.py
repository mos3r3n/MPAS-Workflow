#!/usr/bin/env python3

'''
 (C) Copyright 2026 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.
'''

import itertools
import re

'''
CylcParams: write the per-member and per-lead-time copies of tasks and families of a generated
suite file once, as cylc task parameters, e.g., the 80 sections

  [[Forecast1]]                     [[Forecast<mem>]]
    inherit = ForecastExec, BATCH     inherit = ForecastExec, BATCH
    script = $origin/bin/Forecast.csh "1" ... "CyclingFC/{{thisCycleDate}}/mem001"
  ...                         ->      script = $origin/bin/Forecast.csh "${MEM}" ... "CyclingFC/{{thisCycleDate}}/mem${MEM_03D}"
  [[Forecast80]]                      [[[environment]]]
    ...                                 MEM = %(mem)d
                                        MEM_03D = %(mem)03d

with
  [task parameters]
    mem = 1..80
    [[templates]]
      mem = %(mem)d

The templates give back the names of the workflow components: members as in Forecast12 or
HofXBG-0hrExec_12, lead or offset hours as in HofXFC-12hrExec or GetObs-12hr.  Two ways of
writing the same values (Forecast12, Variational_12) are two parameters (mem, mem_2).

A group of sections becomes one parameterized section only when that section gives back every
original section exactly: the sections must be the same apart from numbers, and every number that
differs must be the member or lead value of its section, written in a script line or in the name
of an inherited family.  Graph lines are merged when they cover every value of their parameters;
other lines, e.g., with cycle offsets that depend on the lead time, keep the expanded names,
which cylc accepts.
'''

# kinds of numbers in names: (dimension, pattern, template with %s for the parameter name,
# env variable base name).  The member is the last number of a name, after '_' or a letter.
rules = [
  ('fh', r'-(\d+)hr(?![A-Za-z0-9])', '-%%(%s)dhr', 'FH'),
  ('fh', r'-(\d+)hr(?=[A-Z_])', '-%%(%s)dhr', 'FH'),
  ('mem', r'_(\d+)$', '_%%(%s)d', 'MEM'),
  ('mem', r'(?<=[A-Za-z])(\d+)$', '%%(%s)d', 'MEM'),
]
formats = ['%03d', '%d']
scriptKeys = r'^\s*(script|pre-script|post-script|env-script)\s*='
namePattern = re.compile(r'(?<![\w\-])[A-Za-z][\w\-]*')

def split(name:str):
  '''
  name without its member and lead values, e.g., HofXFC-12hrExec_3 ->
  ('HofXFC{fh}Exec{mem}', {'fh': (12, '-%(p)dhr'), 'mem': (3, '_%(p)d')})
  '''
  values = {}
  key = name
  for d, pattern, template, _ in rules:
    if d in values:
      continue
    if d == 'mem' and re.search(r'(km|hr)$', key):
      continue
    m = re.search(pattern, key)
    if m is not None and m.group(1) == str(int(m.group(1))):
      values[d] = (int(m.group(1)), template)
      key = key[:m.start()] + '{'+d+'}' + key[m.end():]
  return key, values

class CylcParams():
  def __init__(self, suite:str, minGroupSize:int=3):
    self.suite = suite
    self.minGroupSize = minGroupSize
    self.params = {}   # (dim, template, values) -> parameter name
    self.names = {}    # expanded name -> parameterized form, e.g., Forecast12 -> Forecast<mem>
    self.nameValues = {}  # expanded name -> {parameter: value}

  def _param(self, d, template, values):
    k = (d, template, tuple(values))
    if k not in self.params:
      used = [p for (dd, _, _), p in self.params.items() if dd == d]
      self.params[k] = d if len(used) == 0 else d+'_'+str(len(used)+1)
    return self.params[k]

  def restyle(self):
    head, sep, runtime = self.suite.partition('\n[runtime]\n')
    if sep == '':
      return self.suite

    # sections of top-level namespaces
    parts = re.split(r'(?m)^(?=  \[\[[^\[\]]+\]\] *$)', runtime)
    preamble, sections = parts[0], parts[1:]
    named = [(re.match(r'  \[\[([^\[\]]+)\]\]', t).group(1), t) for t in sections]

    # namespaces with a child that does not carry the same values stay written out, e.g.,
    # GetObs-0hr, the parent of the task GetObs
    kids = {}
    for name, text in named:
      m = re.search(r'(?m)^ *inherit *= *(.+?) *$', text)
      if m is not None:
        for p in m.group(1).split(','):
          kids.setdefault(p.strip(), []).append(name)
    def aliased(name, values):
      for child in kids.get(name, []):
        cv = split(child)[1]
        if any(d not in cv or cv[d][0] != v[0] for d, v in values.items()):
          return True
      return False

    # groups of sections by name key and templates
    groups = {}
    for i, (name, text) in enumerate(named):
      key, values = split(name)
      if len(values) == 0 or aliased(name, values):
        continue
      tkey = (key, tuple(sorted((d, t) for d, (v, t) in values.items())))
      groups.setdefault(tkey, []).append((i, {d: v for d, (v, t) in values.items()}))

    # parameters of the groups that can be loops: complete, more than one value
    candidates = {}
    for (key, templates), members in groups.items():
      if len(members) < self.minGroupSize:
        continue
      templates = dict(templates)
      ds = sorted(templates)
      # a dimension with one value stays in the name
      for d in list(ds):
        vs = {v[d] for _, v in members}
        if len(vs) == 1:
          key = key.replace('{'+d+'}', self._fill(templates[d], vs.pop()))
          ds.remove(d)
      if len(ds) == 0:
        continue
      sets = {d: sorted({v[d] for _, v in members}) for d in ds}
      combos = {tuple(v[d] for d in ds) for _, v in members}
      if len(combos) != len(members) or combos != set(itertools.product(*[sets[d] for d in ds])):
        continue
      pnames = {d: self._param(d, templates[d], sets[d]) for d in ds}
      form = key
      for d in ds:
        form = form.replace('{'+d+'}', '<'+pnames[d]+'>')
      form = form.replace('><', ',')
      candidates[(key, tuple(ds))] = (form, pnames, templates, members)
      for i, v in members:
        self.names[named[i][0]] = form
        self.nameValues[named[i][0]] = {pnames[d]: v[d] for d in ds}

    # children of each namespace
    children = {}
    for name, text in named:
      m = re.search(r'(?m)^ *inherit *= *(.+?) *$', text)
      if m is not None:
        for p in m.group(1).split(','):
          children.setdefault(p.strip(), []).append(name)

    # collapse each group whose sections are the same apart from its values.  A namespace that
    # others inherit from can be a loop only when all its children are loops with the same
    # values (e.g., not GetObs-0hr, the parent of the task GetObs); repeat until no group fails
    failed = set()
    while True:
      out = {}
      collapsedNames = set()
      texts = {}
      for gk, (form, pnames, templates, members) in candidates.items():
        if gk in failed:
          continue
        text = self._collapse(form, pnames, templates, [(v, named[i][1]) for i, v in members])
        if text is None:
          failed.add(gk)
          continue
        texts[gk] = text
        collapsedNames |= {named[i][0] for i, _ in members}
      bad = set()
      for gk in texts:
        for i, _ in candidates[gk][3]:
          parent = named[i][0]
          for child in children.get(parent, []):
            if child not in collapsedNames or any(
                self.nameValues[child].get(p) != v for p, v in self.nameValues[parent].items()):
              bad.add(gk)
      if len(bad) == 0:
        break
      failed |= bad
      for gk in bad:
        for i, _ in candidates[gk][3]:
          self.names.pop(named[i][0], None)
    for gk, text in texts.items():
      first = True
      for i, _ in candidates[gk][3]:
        out[i] = text if first else ''
        first = False

    if len(out) == 0:
      return self.suite

    # parameters that are used
    used = {}
    for n in collapsedNames:
      for p, v in self.nameValues[n].items():
        used.setdefault(p, set()).add(v)

    runtime = preamble + ''.join(out.get(i, t) for i, (n, t) in enumerate(named))
    head = self._graph(head, collapsedNames)

    lines = ['[task parameters]']
    templ = []
    for (d, template, values), p in sorted(self.params.items(), key=lambda x: x[1]):
      if p in used:
        lines.append('  '+p+' = '+self._values(values))
        templ.append('    '+p+' = '+(template % p))
    lines += ['  [[templates]]'] + templ
    block = '\n'.join(lines)+'\n\n'
    i = head.find('[scheduler]')
    if i < 0:
      i = head.find('[scheduling]')
    head = head[:i] + block + head[i:]
    return head + sep + runtime

  @staticmethod
  def _fill(template, value):
    '''
    the name part of one value, e.g., ('-%%(%s)dhr', 12) -> '-12hr'
    '''
    return (template % 'x') % {'x': value}

  @staticmethod
  def _values(values):
    v = sorted(values)
    if len(v) > 2 and v == list(range(v[0], v[-1]+1)):
      return str(v[0])+'..'+str(v[-1])
    step = v[1]-v[0] if len(v) > 1 else 0
    if len(v) > 2 and step > 0 and v == list(range(v[0], v[-1]+1, step)):
      return str(v[0])+'..'+str(v[-1])+'..'+str(step)
    return ', '.join(str(x) for x in v)

  def _inherit(self, text, values):
    '''
    inherited families with the values of this section in their names -> parameterized form
    '''
    def sub(m):
      parents = []
      for p in m.group(2).split(','):
        p = p.strip()
        form = self.names.get(p)
        if form is not None and all(values.get(q) == v for q, v in self.nameValues[p].items()):
          parents.append(form)
        else:
          parents.append(p)
      return m.group(1)+', '.join(parents)
    return re.sub(r'(?m)^( *inherit *= *)(.+?) *$', sub, text)

  def _collapse(self, form, pnames, templates, members):
    '''
    one parameterized section for a group, or None
    '''
    texts = []
    for v, t in members:
      body = t.split('\n', 1)[1] if '\n' in t else ''
      texts.append(self._inherit(body, {pnames[d]: x for d, x in v.items() if d in pnames}))
    split = [re.split(r'(\d+)', t) for t in texts]
    n = len(split[0])
    if any(len(s) != n for s in split):
      return None
    for j in range(0, n, 2):
      if any(s[j] != split[0][j] for s in split):
        return None

    ds = list(pnames)
    body = list(split[0])
    env = {}
    for j in range(1, n, 2):
      vals = [s[j] for s in split]
      if all(x == vals[0] for x in vals):
        continue
      found = None
      for d in ds:
        for f in formats:
          if all(s[j] == f % v[d] for s, (v, _) in zip(split, members)):
            found = (d, f)
            break
        if found is not None:
          break
      if found is None:
        return None
      line = ''.join(body[:j]).rsplit('\n', 1)[-1]
      if re.match(scriptKeys, line) is None:
        return None
      d, f = found
      base = [r[3] for r in rules if r[0] == d][0]
      var = base + ('' if pnames[d] == d else pnames[d][len(d):].upper())
      var += '_03D' if f == '%03d' else ''
      env[var] = f.replace('%', '%('+pnames[d]+')')
      body[j] = '${'+var+'}'

    text = '  [['+form+']]\n'+''.join(body)
    if len(env) > 0:
      text = text.rstrip('\n')+'\n    [[[environment]]]\n' \
        +''.join('      '+k+' = '+v+'\n' for k, v in sorted(env.items()))
    return text

  def _graph(self, head, collapsedNames):
    '''
    merge graph lines that differ only by the values of parameterized namespaces
    '''
    g = head.find('[[graph]]')
    if g < 0:
      return head
    graph = head[g:].split('\n')
    allValues = {}
    for n in collapsedNames:
      for p, v in self.nameValues[n].items():
        allValues.setdefault(p, set()).add(v)

    def template(line):
      combo = {}
      ok = [True]
      def sub(m):
        nm = m.group(0)
        if nm not in collapsedNames:
          return nm
        for p, v in self.nameValues[nm].items():
          if combo.get(p, v) != v:
            ok[0] = False
          combo[p] = v
        return self.names[nm]
      t = namePattern.sub(sub, line)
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
      if all(sorted(allValues[p]) == sets[p] for p in ps) and got == full and len(got) == len(lines):
        graph[lines[0][0]] = t
        drop |= {i for i, _ in lines[1:]}
    graph = [l for i, l in enumerate(graph) if i not in drop]
    return head[:g] + '\n'.join(graph)

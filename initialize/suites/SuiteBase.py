#!/usr/bin/env python3

'''
 (C) Copyright 2023 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.
'''

import os
import re
import shutil
import subprocess
import sys
import tempfile

from initialize.config.Logger import Logger
from initialize.config.Config import Config
from initialize.config.TaskFamily import placeholdertask

from initialize.framework.HPC import HPC
from initialize.framework.Workflow import Workflow
from initialize.suites.CylcParams import CylcParams

class SuiteBase(Logger):
  def __init__(self, conf:Config):
    super().__init__()
    self.c = {}
    self.c['hpc'] = HPC(conf)
    self.c['workflow'] = Workflow(conf)
    self.c['experiment'] = None

    self.queueComponents = []
    self.dependencyComponents = []
    self.taskComponents = []

    self._queues = []
    self._dependencies = []
    self._tasks = []

    self.logPrefix = self.__class__.__name__+': '
    host = os.getenv('NCAR_HOST')
    if host == "derecho":
      self.suiteFileName = 'flow.cylc'
    elif host == "cheyenne":
      self.suiteFileName = 'suite.rc'

  def __msg(self, text, *args, **kwargs):
    self.log(text, *args, **kwargs)
    return

  def submit(self):
    scriptDir = self.c['experiment']['mainScriptDir']
    cmd = ['rm', '-rf', scriptDir]
    self.__msg(' '.join(cmd), level=self.MSG_DEBUG)
    sub = subprocess.run(cmd)

    cmd = ['mkdir', '-p', scriptDir]
    self.__msg(' '.join(cmd), level=self.MSG_DEBUG)
    sub = subprocess.run(cmd)

    host = os.getenv('NCAR_HOST')
    cylcEnv = os.getenv('CYLC_ENV')
    if host == "derecho":
      modScript = '/etc/profile.d/z00_modules.sh'
      conda = cylcEnv
    elif host == "cheyenne":
      modScript = '/etc/profile.d/modules.sh'
      conda = 'npl'
    else:
      modScript = ''
      conda = ''

    ## task defaults inherited by others
    self._tasks += ["""
  [[root]]
    pre-script = "cd  $origin/"
    [[[environment]]]
      origin = """+scriptDir+"""
    [[[events]]]
      # prevents jobs from sitting in submitted state for longer than 'submission timeout'
      submission timeout = """+self.c['workflow']['submission timeout']+"""
      submission timeout handlers = cylc poll %(workflow)s '%(id)s:*'; sleep 20; cylc trigger %(workflow)s '%(id)s:*' ''']

  [[BATCH]]
    # load conda + activate """ + conda + """
    init-script = '''
source """ + modScript + """
module load conda//latest
conda activate """ + conda + """

'''
    # default job and directives
"""+self.c['hpc'].multitask.job()+self.c['hpc'].multitask.directives()+"""

  [[SingleBatch]]
    # load conda + activate npl
    init-script = '''
source """ + modScript + """
module load conda/latest
conda activate """ + conda + """
'''
    # default job and directives
"""+self.c['hpc'].singletask.job()+self.c['hpc'].singletask.directives()+"""

    # override submission timeout
    [[[events]]]
      submission timeout = PT3M

  [["""+placeholdertask+"""]]"""]

    for k in self.queueComponents:
      self._queues += ['''
    # '''+ k]
      self._queues += self.c[k]._queues
      self._queues += ['''
    [[['''+placeholdertask+''']]]
      members = '''+placeholdertask+'''
      limit = '''+str(self.c['workflow']['max concurrent placeholder tasks'])]

    for k in self.dependencyComponents:
      self._dependencies += ['''
    # '''+ k]
      self._dependencies += self.c[k]._dependencies

    for k in self.taskComponents:
      self._tasks += ['''
  # '''+ k]
      self._tasks += self.c[k]._tasks

    self.__export()
    self.__lint()

    suiteSpec = [
      'bin',
      'config',
      'scenarios',
      self.suiteFileName,
      'test',
      'tools',
    ]
    for spec in suiteSpec:
      cmd = ['cp', '-rP', spec, scriptDir+'/']
      self.__msg(' '.join(cmd), level=self.MSG_DEBUG)
      sub = subprocess.run(cmd)

    cmd = ['./submit.csh']
    self.__msg(' '.join(cmd), level=self.MSG_DEBUG)
    sub = subprocess.run(cmd)

  def __lint(self):
    '''
    check the suite file with `cylc lint` (workflow.cylc lint: off, summary, or strict)
    '''
    mode = self.c['workflow']['cylc lint']
    # a bare off in yaml is read as False
    if mode in [False, 'False', 'false', 'off']:
      return
    mode = str(mode)

    if shutil.which('cylc') is None:
      self.__msg('cylc lint: cylc command not found; suite file not checked', level=self.MSG_QUIET)
      return

    # lint a copy of the suite file alone, so that no other file of the repository is checked
    with tempfile.TemporaryDirectory() as lintDir:
      shutil.copy(self.suiteFileName, lintDir)
      cmd = ['cylc', 'lint', '--exit-zero', '--color=never',
             '--ruleset', self.c['workflow']['cylc lint ruleset']]
      for code in self.c['workflow']['cylc lint ignore']:
        cmd += ['--ignore', str(code)]
      cmd += [lintDir]
      self.__msg(' '.join(cmd), level=self.MSG_DEBUG)
      sub = subprocess.run(cmd, capture_output=True, text=True)

    if sub.returncode != 0:
      self.__msg('cylc lint failed: '+(sub.stderr.strip() or sub.stdout.strip()), level=self.MSG_QUIET)
      if mode == 'strict':
        sys.exit(1)
      return

    # issue lines look like: [S004] flow.cylc:12: Second level sections should be indented ...
    issues = [l for l in sub.stdout.splitlines() if re.match(r'^\[[A-Z]+[0-9]+\] ', l)]
    ignored = self.c['workflow']['cylc lint ignore']
    if len(issues) == 0:
      self.__msg('cylc lint: no issues in '+self.suiteFileName
                 +(' (ignoring '+', '.join(str(c) for c in ignored)+')' if len(ignored) > 0 else ''),
                 level=self.MSG_QUIET)
      return

    counts = {}
    for l in issues:
      code = l.split(']')[0][1:]
      text = l.split(': ', 1)[-1]
      if code not in counts:
        counts[code] = [0, text]
      counts[code][0] += 1
    self.__msg('cylc lint: '+str(len(issues))+' issues in '+self.suiteFileName
               +' (workflow.cylc lint: '+mode+')', level=self.MSG_QUIET)
    for code in sorted(counts):
      self.__msg('  '+code+': '+str(counts[code][0])+' x '+counts[code][1], level=self.MSG_QUIET)

    if mode == 'strict':
      for l in issues:
        self.__msg('  '+l, level=self.MSG_QUIET)
      self.__msg('cylc lint: workflow not submitted; fix the issues or set workflow.cylc lint'
                 ' to summary or off, or list codes in workflow.cylc lint ignore', level=self.MSG_QUIET)
      sys.exit(1)

  def __export(self):
    '''
    export suite file that instructs cylc
    '''
    # define suite file
    suiterc = [
'''

# '''+self.suiteFileName+''' is automatically generated.  Modifying it directly will not give the
#  intended result.  See '''+self.__class__.__name__+''' class for implementation information.

[meta]
  title = '''+self.c['experiment']['title']+'''

[scheduler]
  UTC mode = False

[scheduling]
  initial cycle point = '''+self.c['workflow']['restart cycle point']+'''
  final cycle point   = '''+self.c['workflow']['final cycle point']+'''

  # Maximum number of simultaneous active dates;
  # useful for constraining non-blocking flows
  # and to avoid over-utilization of login nodes
  # hint: execute 'ps aux | grep $USER' to check your login node overhead
  # default: 3
  runahead limit = P'''+str(self.c['workflow']['max active cycle points']-1)+'''

  [[queues]]
'''+''.join(self._queues)+'''

  [[graph]]
'''+''.join(self._dependencies)+'''

[runtime]
'''+''.join(self._tasks)]

    # the member and lead-time copies of tasks as cylc task parameters;
    # MPAS_WORKFLOW_CYLC_TASK_PARAMETERS (True or False) overrides workflow.cylc task parameters
    useParameters = os.getenv('MPAS_WORKFLOW_CYLC_TASK_PARAMETERS')
    if useParameters is None:
      useParameters = self.c['workflow']['cylc task parameters']
    if str(useParameters) in ['True', 'true', '1']:
      suiterc = [CylcParams(''.join(suiterc)).restyle()]

    # write suite to text file
    with open(self.suiteFileName, 'w') as f:
      f.writelines(suiterc)
      f.close()
    return

# Register all suite classes
from initialize.suites.Cycle import Cycle
from initialize.suites.GenerateExternalAnalyses import GenerateExternalAnalyses
from initialize.suites.GenerateObs import GenerateObs
from initialize.suites.ForecastFromExternalAnalyses import ForecastFromExternalAnalyses
from initialize.suites.CloudDirectInsertion import CloudDirectInsertion
from initialize.suites.CloudDirectInsertionCycle import CloudDirectInsertionCycle

suiteDict = {
  'Cycle': Cycle,
  'ForecastFromExternalAnalyses': ForecastFromExternalAnalyses,
  'GenerateExternalAnalyses': GenerateExternalAnalyses,
  'GenerateObs': GenerateObs,
  'CloudDirectInsertion': CloudDirectInsertion,
  'CloudDirectInsertionCycle': CloudDirectInsertionCycle,
}

def SuiteLookup(suiteName:str, conf:Config):
  return suiteDict[suiteName](conf)

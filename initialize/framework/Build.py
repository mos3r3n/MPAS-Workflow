#!/usr/bin/env python3

'''
 (C) Copyright 2023 UCAR

 This software is licensed under the terms of the Apache Licence Version 2.0
 which can be obtained at http://www.apache.org/licenses/LICENSE-2.0.
'''
import os
import sys
from pathlib import Path

from initialize.config.Component import Component
from initialize.config.Config import Config

from initialize.data.Model import Model
from initialize.framework.Site import currentSite

class Build(Component):
  variablesWithDefaults = {
    ## mpas bundle
    # mpas-bundle build directory
    'mpas bundle': ['/replace/this/in/host/specific/code/below', str],

    # optional double-precision build
    #'mpas bundle': ['/glade/work/guerrett/pandac/build/mpas-bundle_gnu-openmpi_22MAR2023', str],

    # forecast directory
    # defaults to bundle build, otherwise specify full directory
    #'forecast directory': ['bundle', str],
    'forecast directory': ['/replace/this/in/host/specific/code/below/', str],

    ## bundle compiler used
    # {compiler}-{mpi-implementation}/{version} combination that selects the JEDI module used to build
    # the executables described herein
    'bundle compiler used': ['gnu-openmpi', str,
      ['gnu-openmpi', 'intel-impi']],
  }

  def __init__(self, config:Config, model:Model=None):
    self.logPrefix = self.__class__.__name__+': '

    # set site dependent defaults (sites/<site>/site.yaml) before invoking Component ctor
    site = currentSite()
    for key in ['mpas bundle', 'bundle compiler used', 'forecast directory']:
      v = site.get('build.'+key)
      if isinstance(v, list):
        self.variablesWithDefaults[key] = [v[0], str, v[1]]
      elif v is not None:
        self.variablesWithDefaults[key] = [v, str]
    if config._bundle_dir != None:
      self.variablesWithDefaults['mpas bundle'] = [config._bundle_dir, str]

    # Ungrib
    wpsBuildDir = site.get('build.WPS build directory', '')
    # Mean state calculator
    meanStateBuildDir = site.get('build.mean state build directory', '')

    super().__init__(config)

    ###################
    # derived variables
    ###################

    # MPAS-JEDI
    # ---------
    ## Variational
    self._set('VariationalEXE', 'mpasjedi_variational.x')
    self._set('VariationalBuildDir', self['mpas bundle']+'/bin')

    ## EnsembleOfVariational
    self._set('EnsembleOfVariationalEXE', 'mpasjedi_eda.x')
    self._set('EnsembleOfVariationalBuildDir', self['mpas bundle']+'/bin')

    ## EnKF
    self._set('EnKFEXE', 'mpasjedi_enkf.x')
    self._set('EnKFBuildDir', self['mpas bundle']+'/bin')

    ## HofX
    self._set('HofXEXE', 'mpasjedi_hofx3d.x')
    self._set('HofXBuildDir', self['mpas bundle']+'/bin')

    ## RTPP
    self._set('RTPPEXE', 'mpasjedi_rtpp.x')
    self._set('RTPPBuildDir', self['mpas bundle']+'/bin')

    ## RTPS
    self._set('RTPSEXE', 'mpasjedi_rtps.x')
    self._set('RTPSBuildDir', self['mpas bundle']+'/bin')

    ## SACA
    self._set('SACAEXE', 'mpasjedi_saca.x')
    self._set('SACABuildDir', self['mpas bundle']+'/bin')

    if model is not None:

      # MPAS-Model
      # ----------
      self._set('InitBuildDir', self['mpas bundle']+'/bin')
      self._set('InitEXE', 'mpas_init_'+model['MPASCore'])

      # either use forecast executable from the bundle or a separate MPAS-Atmosphere build
      self.log('self[mpas bundle] ' + self['mpas bundle'], level=self.MSG_DEBUG)
      self.log('self[forecast directory] ' + self['forecast directory'], level=self.MSG_DEBUG)
      if self['forecast directory'] == 'bundle':
        self._set('ForecastBuildDir', self['mpas bundle']+'/bin')
        self._set('ForecastEXE', 'mpas_'+model['MPASCore'])
      else:
        # look for atmosphere_model in the provided directory (original behavior)
        forecastDir = self['forecast directory']
        forecastExe = model['MPASCore']+'_model'
        self.log('looking for ' + forecastDir + '/' + forecastExe, level = self.MSG_DEBUG)
        if Path(forecastDir + '/' + forecastExe).is_file():
          self._set('ForecastBuildDir', forecastDir)
          self._set('ForecastEXE', forecastExe)
          self.log('Setting ForecastBuildDir to ' + forecastDir + ' , ForecastEXE to ' + forecastExe, level=self.MSG_QUIET)
        else:
          # if atmosphere_model wasn't found look for mpas_atmosphere
          forecastExe = 'mpas_'+model['MPASCore']
          self.log('looking for ' + forecastDir + '/' + forecastExe, level = self.MSG_DEBUG)
          if Path(forecastDir + '/' + forecastExe).is_file():
            self._set('ForecastBuildDir', forecastDir)
            self._set('ForecastEXE', forecastExe)
            self.log('Setting ForecastBuildDir to ' + forecastDir + ' , ForecastEXE to ' + forecastExe, level=self.MSG_QUIET)
          else:
            # if mpas_atmosphere wasn't found in the provided directory, look in bin
            forecastDir = forecastDir + '/bin'
            self.log('looking for ' + forecastDir + '/' + forecastExe, level = self.MSG_DEBUG)
            if Path(forecastDir + '/' + forecastExe).is_file():
              self._set('ForecastBuildDir', forecastDir)
              self._set('ForecastEXE', forecastExe)
              self.log('Setting ForecastBuildDir to ' + forecastDir + ' , ForecastEXE to ' + forecastExe, level=self.MSG_QUIET)
            else:
              self.log('could not find forecast executable in ' + self['forecast directory'], level=self.MSG_QUIET)

      # MPAS-Atmosphere lookup tables
      lookupDir = site.get('build.MPAS lookup directory')
      if lookupDir is not None:
        lookupDir = lookupDir.replace('{{mpas bundle}}', self['mpas bundle'])
        lookupDir = lookupDir.replace('{{MPASCore}}', model['MPASCore'])
        self._set('MPASLookupDir', lookupDir)
        self._set('MPASLookupFileGlobs', site.get('build.MPAS lookup file globs', []))

      # Alternatively, use a stand-alone single-precision build of MPAS-A with GNU-MPT
      #self._set('ForecastBuildDir', '/glade/p/mmm/parc/liuz/pandac_common/20220309_mpas_bundle/code/MPAS-gnumpt-single')
      #self._set('ForecastEXE', model['MPASCore']+'_model')

      # Note: this also requires modifying bin/Forecast.csh:
      #-source config/environmentJEDI.csh
      #+source config/environmentMPT.csh
      #-  mpiexec ./${ForecastEXE}
      #-  #mpiexec_mpt ./${ForecastEXE}
      #+  #mpiexec ./${ForecastEXE}
      #+  mpiexec_mpt ./${ForecastEXE}


    # Non-bundle applications
    # =======================

    # ERA5 to intermediate file
    self._set('era5_to_int', 'era5_to_int.py')
    self._set('era5_to_intBuildDir', '/glade/campaign/mmm/parc/ivette/pandac/converters/era5_to_int')

    # Ungrib
    # ------
    self._set('ungribEXE', 'ungrib.exe')
    self._set('WPSBuildDir', wpsBuildDir)

    # Obs2IODA-v3
    # -----------
    self._set('obs2iodaEXE', 'obs2ioda')
    self._set('obs2iodaBuildDir', self['mpas bundle'] + '/bin')

    # ARO (airborne GNSS-RO) IODA converter
    # --------------------------------------
    # script name (gnssaro_netcdf2ioda.py / gnssaro_bufr2ioda.py) is chosen at run time
    # in ObsToIODA.csh based on observations.AROFormat; both live in this directory
    self._set('AROConverterBuildDir', '/glade/work/ivette/pandac/ioda-converters/src/gnssro')
    # built nightly; not tied to 'mpas bundle' since this bundle may not include pyiodaconv
    pyVersionDir = 'python{}.{}'.format(sys.version_info.major, sys.version_info.minor)
    AROPyiodaconvBundle = '/glade/derecho/scratch/jwittig/repos-s/mpas-bundle-cron/build-gnu-1p_latest'
    self._set('AROPyiodaconvPath', AROPyiodaconvBundle + '/lib/' + pyVersionDir)

    # Mean state calculator
    # ---------------------
    #self._set('meanStateExe', 'mpasjedi_ens_mean_variance.x')
    #self._set('meanStateBuildDir', '/glade/work/taosun/Derecho/MPAS/JEDI_MPAS/build_intel'+'/bin')
    self._set('meanStateExe', 'average_netcdf_files_parallel_mpas.x')
    self._set('meanStateBuildDir', meanStateBuildDir)
    self.log('self meanStateBuildDir ' + self['meanStateBuildDir'], level=self.MSG_DEBUG)

    self._cshVars = list(self._vtable.keys())
    self.log('self._cshVars ' + str(self._cshVars), level=self.MSG_NOISY)

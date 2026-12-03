Sites
=====

Each directory `sites/<site>/` describes one machine in `site.yaml`.  The workflow reads it through
`initialize/framework/Site.py`:

| Entry | Used by | Meaning |
|---|---|---|
| `suite file` | `SuiteBase` | name of the generated suite file (`flow.cylc` for cylc 8) |
| `scratch` | `HPC` | default `hpc.top directory`; `hpc.TMPDIR` is `<scratch>/{{USER}}/temp` |
| `cylc.module script`, `cylc.conda environment` | `SuiteBase` | `init-script` of the `BATCH` family; `$VARIABLES` are expanded from the calling environment |
| `scheduler.type` | `Task` | batch system (`pbspro`) |
| `scheduler.max processors per node`, `max processors per gpu node`, `max memory per node` | `Task` | node size used in the `select` statements |
| `scheduler.queues` | `Task`, `Config` | accepted queues; a job queue outside the list stops the workflow generation, and configuration-level queues outside it are converted to the first one. Without a list, queues are not checked |
| `hpc` | `HPC` | defaults of the `hpc` section, as `value` or `[value, [options]]` |
| `build` | `Build` | defaults of `mpas bundle`, `bundle compiler used` and `forecast directory`, and the `WPS build directory`, `mean state build directory`, `MPAS lookup directory` and `MPAS lookup file globs` (`{{mpas bundle}}` and `{{MPASCore}}` are substituted) |

Choosing a site
---------------
The site is `$MPAS_WORKFLOW_SITE`, or else `$NCAR_HOST` (`derecho` on Derecho).

Sites outside this repository
-----------------------------
A site can be maintained in a separate repository, e.g., one that holds the site, its scenarios,
and this repository as a git submodule.  Point the workflow at it with

```shell
export MPAS_WORKFLOW_SITE=mysite
export MPAS_WORKFLOW_SITE_DIR=/path/to/my-sites      # contains mysite/site.yaml
./Run.py /path/to/my-scenario.yaml
```

`MPAS_WORKFLOW_SITE_DIR` may list several directories separated by `:`; they are searched in order
before `sites/` of this repository, so an external directory can also replace a built-in site.

Not yet covered by the site layer: the run-time environment scripts (`env-setup/machine.*`,
`config/environment*.csh`), which still select the machine with `NCAR_HOST`, and data paths in
`scenarios/defaults/*.yaml`.

Testing
-------
`python3 test/test_sites.py` checks the site lookup and the scheduler settings.

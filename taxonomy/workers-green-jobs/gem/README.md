# Global Energy Monitor data (Indonesia)

Indonesian rows of the Global Coal Mine Tracker (August 2026) and the coal-mine paths of the Global Energy Ownership
Tracker (November 2026), kept by `pipeline/gem_build.py`. Licensed CC BY 4.0: credit "Global Energy Monitor, Global Coal
Mine Tracker" wherever the data is shown.

To refresh: download the new release from https://globalenergymonitor.org/projects/global-coal-mine-tracker/ (with the
ownership supplement), then run `python3 -I pipeline/gem_build.py --gcmt <tracker.xlsx> --geot <ownership.xlsx>` and
`python3 -I pipeline/wgj_regional.py`, then `python3 -I pipeline/wgj_analysis.py`.

Workforce Size is everyone working at the mine site, whoever employs them. "Workforce Accuracy = Estimate" marks GEM's
machine-learning estimate where no source reports the figure.

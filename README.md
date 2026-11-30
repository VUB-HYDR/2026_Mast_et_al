# 2026_Mast_et_al

Here we present the repository containing the scripts to reproduce the results of the manuscript by Mast et al. 2026 (submitted), titled "Continental integration reduces vulnerability of expanding African power systems to extreme weather events". Additional data accompanying the study can be found on [Zenodo](https://zenodo.org/uploads/24564424).

Abstract:
> As part of Africa's aim to establish a continentally integrated electricity market, the buildout of renewable generation capacity will continue accelerating across the continent.  However, opting for a strong reliance on variable resources may introduce new resilience challenges, as extreme weather events—such as periods of low solar, wind and hydro availability or elevated demand—increasingly shape system operation and adequacy. Here we identify the most relevant weather-related extremes impacting the continent's evolving power infrastructure, using the newly developed PyPSA-CMP model for high-resolution dispatch simulations of future African electricity systems stress-tested against decades of weather data. We show that moving from fossil-hydro-heavy towards continentally integrated renewable-rich systems could safeguard expanding systems against drought risks. Furthermore, a coordinated deployment of cross-border transmission infrastructure across Africa's power pools strengthens overall resilience against extreme weather impacts, especially compound events. Our results highlight the added value of coordinated continental grid integration for system resilience.

## Overview

1. Clone the GitHub repository:
```bash
git clone https://github.com/VUB-HYDR/2026_Mast_et_al.git
```
2. Install the conda environment.
```bash
conda env create -f environment.yaml 
```
3. Download and unzip the data from Zenodo and save in the folder `inputs`.
4. The python scripts can be run in sequence to (i) create the PyPSA-CMP network (`01_create_network.py`), (ii) solve the PyPSA network (`02_solve_network.py`) (Note that the solver option can be adapted in the configuration), or use the solved networks (provided on Zenodo) to (iii) identify the extreme events based on unmet electricity demand and shadow prices/operating reserves (`03_extreme_event_identification.py`), (iv) characterise the extreme events (`04_extreme_event_characterisation.py`) and (v) determine the trade responses (`05_trade_response.py`).

```
├── 01_create_network.py
├── 02_solve_network.py
├── 03_extreme_event_identification.py
├── 04_extreme_event_characterisation.py
├── 05_trade_response.py
```

## PyPSA-CMP

For the purpose of this study, we developed PyPSA-CMP, an open-source power system model of the African continent implemented within the PyPSA framework (Brown et al., 2018). PyPSA-CMP is formulated as a linear economic dispatch model that simulates least-cost system operation subject to technical constraints, while aligning with the long-term planning assumptions of the Continental Master Plan (CMP) (AUDA-NEPAD, 2023). For the CMP's planned 2040 power system design, system operation is simulated at hourly temporal resolution for individual weather years, using a one-year optimisation horizon with perfect foresight. Further details can be found in the methods section of the study.

To our knowledge, this study represents the first application of an open-source continent-wide African power system model that combines: (i) hourly operational simulation, (ii) multi-decadal historical weather variability, (iii) spatially explicit representation of solar, wind and hydropower resources, (iv) scenarios of continental grid integration, and (v) a framework on identification of the impacts of weather and climate extremes.

## Data availability

All data used to design the PyPSA-CMP model are open-source available. A detailed description can be found in the methods section of the study. The table below provides a brief overview:

|Variable|Description|Source|
|---|---|---|
|Demand|Hourly country-level load profiles from DemandCast framework scaled to the projected 2040 demand levels according to the CMP.|Steijn et al. (2025); AUDA-NEPAD (2021, 2023)|
|Solar PV & Onshore wind|Hourly country-level generation profiles from the Model Supply Regions (MSR) framework spanning weather years 1980-2016. MSRs are spatially explicit regions that define the 5% most attractive candidate sites for solar PV and wind power plant development at the country level, where attractiveness is defined by the lowest plant-level levelised cost of electricity (LCOE). The original framework was adapted to allow processing multiple weather years. |Sterl et al. (2022); Adapted MSR framework (https://github.com/VUB-HYDR/model_supply_regions.git)|
|Hydropower|Seasonal plant-level inflow profiles from the AfREP-Hydro database spanning weather years 1980-2016. Hydropower plants, both run-of-river and reservoir, are represented as site-specific technologies to capture each plant’s unique characteristics such as geospatial location, river basin, storage size, design discharge, and inter- and intra- annual river flow variability.|Sterl et al. (2021); IRENA (2021)|
|CMP system design|2040 system design as planned according to the CMP including installed generation, storage and transmission capacities from the Mwanga database.|AUDA-NEPAD (2021, 2023)|

## Contributors

Tinne Mast, Wim Thiery, Ruchi Gupta, Sebastian Sterl.

## License

This project is licensed under the MIT License. See also the [LICENSE](https://github.com/VUB-HYDR/2026_Mast_et_al/blob/main/LICENSE) file.

## References
Brown, T., Hörsch, J., & Schlachtberger, D. (2018). PyPSA: Python for Power System Analysis. https://doi.org/10.5334/jors.188

AUDA-NEPAD. (2023). The African Continental Power Systems Masterplan Synthesis Report-Quantifying the Transformative Value of a Continent-Wide Electricity Power Network. www.nepad.org.

Steijn, K., Goli, V. P., & Antonini, E. (2025). DemandCast: Global hourly electricity demand forecasting. http://arxiv.org/abs/2510.08000

AUDA-NEPAD. (2021). Mwanga CMP Platform. The African Continental Master Plan - A continental approach to Africa’s energy future. https://cmpmwanga.nepad.org/

Sterl, S., Hussain, B., Miketa, A., Li, Y., Merven, B., Ben Ticha, M. B., Elabbas, M. A. E., Thiery, W., & Russo, D. (2022). An all-Africa dataset of energy model “supply regions” for solar photovoltaic and wind power. Scientific Data 2022 9:1, 9(1), 1–12. https://doi.org/10.1038/s41597-022-01786-5

Sterl, S., Devillers, A., Chawanda, C. J., van Griensven, A., Thiery, W., & Russo, D. (2021). A spatiotemporal atlas of hydropower in Africa for energy modelling purposes. Open Research Europe, 1, 29. https://doi.org/10.12688/openreseurope.13392.1

IRENA. (2021). African renewable electricity profiles for energy modelling database: hydropower. https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2021/Dec/IRENA_Africa_Hydropower_Database_2021.pdf

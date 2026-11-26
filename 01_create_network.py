import os
import pypsa
import pandas as pd
import logging
from pathlib import Path

# -------------
# Logging
# -------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
LOGGER = logging.getLogger(__name__)

# -------------
# Configuration
# -------------

years = list(range(1980,2017))
scenarios = [
      "Baseline", 
      "FullRegionalMD", 
      "FullContinentalMD"
]
base_dir = Path(__file__).resolve().parent
input_dir = os.path.join(base_dir, "inputs")
output_dir = os.path.join(base_dir, "outputs/01_create_network")

# -------------
# Functions
# -------------

def is_leap_year(y):
    """
    Return True if year is a leap year, otherwise False.
    """
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)

# -------------
# Run script
# -------------

for s in scenarios:

      for y in years:
            LOGGER.info("Processing scenario %s, year %s", s, y)
            
            # Load time series profiles
            load_profile = pd.read_csv(os.path.join(input_dir, s,  "demand", f"{s}_{y}_hourly_electricity_demand.csv"), sep=";")
            solar_pv_profile = pd.read_csv(os.path.join(input_dir, s,  "model_supply_regions", f"{s}_{y}_hourly_profiles_solarpv.csv"), sep=";")
            solar_th_profile = pd.read_csv(os.path.join(input_dir, s, "model_supply_regions", f"{s}_{y}_hourly_profiles_solarthermal.csv"), sep=";")
            wind_profile = pd.read_csv(os.path.join(input_dir, s, "model_supply_regions", f"{s}_{y}_hourly_profiles_wind.csv"), sep=";")
            hydro_ror_profile = pd.read_csv(os.path.join(input_dir, s, "hydropower", f"{s}_{y}_hourly_profiles_ror_p_max_pu.csv"), sep=";")
            hydro_res_profile = pd.read_csv(os.path.join(input_dir, s, "hydropower", f"{s}_{y}_hourly_profiles_res_inflow.csv"), sep=";")
            
            # Load CMP inputs
            df_buses = pd.read_csv(os.path.join(input_dir, s, f"{s}_buses.csv"), sep=";", keep_default_na=False)
            df_carriers = pd.read_csv(os.path.join(input_dir, s, f"{s}_carriers.csv"), sep=";", keep_default_na=False)
            df_generators = pd.read_csv(os.path.join(input_dir, s, f"{s}_generators.csv"), sep=";", keep_default_na=False)
            df_storageunits = pd.read_csv(os.path.join(input_dir, s, f"{s}_storage_units.csv"), sep=";", keep_default_na=False)
            df_links = pd.read_csv(os.path.join(input_dir, s, f"{s}_links.csv"), sep=";", keep_default_na=False)

            df_generators["p_max_pu"] = (
                  pd.to_numeric(df_generators["p_max_pu"], errors="coerce")
                  .fillna(1.0)
                  )

            LOGGER.info("Data loaded successfully for %s %s", s, y)

            # Create network
            n = pypsa.Network()

            # Set snapshots
            if is_leap_year(y):
                  hours = 8784
            else:
                  hours = 8760
            n.set_snapshots(pd.date_range(f"{y}-01-01", freq="h", periods=hours))

            # Add carriers
            for _, row in df_carriers.iterrows():
                  n.add("Carrier",
                        name=row["name"],
                        color=row["color"],
                        )

            # Add buses
            for _, row in df_buses.iterrows():
                  n.add("Bus",
                        name=row["bus"],
                        x=row["x"],
                        y=row["y"],
                        carrier=row["carrier"])

            # Add loads
            for _, row in df_buses.iterrows():
                  n.add("Load",
                              name=row['bus'],
                              bus=row['bus'],
                              carrier="AC")

            # Set load time series data
            load_profile.index = n.snapshots
            n.loads_t.p_set = load_profile

            # Add generators
            for _, row in df_generators.iterrows():
                  n.add("Generator",
                        name=f"{row['bus']} {row['name']}",
                        bus=row["bus"],
                        p_nom=row["p_nom"],
                        p_min_pu=row["p_min_pu"],
                        p_max_pu=row["p_max_pu"],
                        marginal_cost=row["marginal_cost"],
                        carrier=row["carrier"],
                        efficiency=row["efficiency"],
                        committable=False)

            # Set generator time series data
            generator_profiles = pd.concat([solar_pv_profile, solar_th_profile, wind_profile, hydro_ror_profile], axis=1)
            generator_profiles.index = n.snapshots
            n.generators_t.p_max_pu = generator_profiles

            # Add load shedding
            p_nom = n.loads_t.p_set.max()
            for _, row in df_buses.iterrows():
                  n.add("Generator",
                        name=f"{row['bus']} load shedding",
                        bus=row['bus'],
                        p_nom=p_nom.get(row['bus'], 0),
                        p_min_pu=0,
                        p_max_pu=1,
                        marginal_cost=1e3,
                        carrier='load shedding',
                        efficiency=1,
                        committable=False)                

            # Add storage units
            for _, row in df_storageunits.iterrows():
                  n.add("StorageUnit",
                        name=f"{row['bus']} {row['name']}",
                              bus=row["bus"],
                              p_nom=row["p_nom"],
                              marginal_cost=row["marginal_cost"],
                              max_hours=row["max_hours"],
                              carrier=row["carrier"],
                              efficiency_store=row["efficiency_store"],
                              efficiency_dispatch=row["efficiency_dispatch"],
                              p_min_pu=row["p_min_pu"],
                              cyclic_state_of_charge=True)
            
            # Set storageunits time series data
            hydro_res_profile.index = n.snapshots
            n.storage_units_t.inflow = hydro_res_profile

            # Add links
            for _, row in df_links.iterrows():
                  n.add("Link",
                              name=row['name'],
                              bus0=row['bus0'],
                              bus1=row['bus1'],
                              p_nom=row['p_nom'],
                              carrier=row['carrier'],
                              efficiency=row['efficiency'])

            # Create output directory
            os.makedirs(os.path.join(output_dir, s), exist_ok=True)

            # Export network to NetCDF
            n.export_to_netcdf(f"{output_dir}/{s}/{s}_{y}.nc")
            LOGGER.info(f"Network exported {s} {y}")

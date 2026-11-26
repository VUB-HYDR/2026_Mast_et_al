import pypsa
import numpy as np
import pandas as pd
import logging
import os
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

hours = sum(
    (pd.Timestamp(f"{y + 1}-01-01") - pd.Timestamp(f"{y}-01-01"))
    / pd.Timedelta(hours=1)
    for y in years
)

scenarios = [
      "Baseline", 
      "FullRegionalMD", 
      "FullContinentalMD"
]

dbs = ["daily", "weekly", "monthly"]

regimes = [
    "elevated demand",
    "solar deficit",
    "solar-wind deficit",
    "wind deficit",
    "solar-wind-hydro deficit",
    "wind-hydro deficit",
    "hydro deficit",
    "unclassified"
]

carriers = {
    "demand": ["load"],
    "solar": ["solar"],
    "wind": ["wind"],
    "hydro": ["ror", "res"],
}

idx = ["ued", "sp"]

base_dir = Path(__file__).resolve().parent
input_dir_ee = os.path.join(base_dir, "outputs", "03_extreme_event_identification")
input_dir_n = os.path.join(base_dir, "outputs", "02_solve_network")
output_dir = os.path.join(base_dir, "outputs", "04_extreme_event_characterisation")
os.makedirs(output_dir, exist_ok=True)

# -------------
# Functions
# -------------

def load_network(input_dir, s, y):
    """
    Load PyPSA network.
    """

    path = f"{input_dir}/{s}/{s}_{y}.nc"

    if not os.path.exists(path):
        LOGGER.warning("Network file not found: %s", path)
        return None

    try:
        LOGGER.info("Loading network: %s", f"{s}_{y}.nc")
        return pypsa.Network(path)
    except Exception:
        LOGGER.exception("Failed to load network: %s", f"{s}_{y}.nc")
        return None
    
def calculate_p(network, cs):
    
    """
    Calculate the hourly generation (res, ror, wind, solar) or demand per bus.
    """

    x_list = []
    
    for sub in cs:

        # res dispatch
        if sub == "res":

            idx = network.storage_units.index[
                (network.storage_units.carrier == sub)
            ]
            x = (
                network.storage_units_t.p[idx]
                .T.groupby(network.storage_units.loc[idx, "bus"])
                .sum().T
            )

        # load
        elif sub == "load":

            x = network.loads_t.p_set

        # solar, wind, ror dispatch
        else:

            idx = network.generators.index[
                (network.generators.carrier == sub) &
                (~network.generators.index.str.endswith("_GEN"))    # exclude generic ror generators
            ]
            x = (
                network.generators_t.p[idx]
                .T.groupby(network.generators.loc[idx, "bus"])
                .sum().T
            )

        x_list.append(x)
    
    x_all = pd.concat(x_list).groupby(level=0).sum()

    return x_all

def calculate_anomaly(series, start, end, mean, std):

    """
    Calculate the anomaly relative to the multiannual mean and standard deviation.
    """

    event_mean = series.loc[start:end].mean()

    if (
        pd.isna(event_mean) 
        or pd.isna(mean) 
        or pd.isna(std) 
        or std == 0
    ):
        return np.nan

    else:
        an = (event_mean - mean) / std
        return an

def classify_regime(row, cutoff):

    """
    Classify events into a stress regime based on
    demand, solar, wind and hydro anomalies.
    """

    demand = row["demand"]
    solar = row["solar"]
    wind = row["wind"]
    hydro = row["hydro"]

    low_solar = solar <= -cutoff
    low_wind = wind <= -cutoff
    low_hydro = hydro <=-cutoff
    high_demand = demand >= cutoff

    if low_solar and low_wind and low_hydro:
        return "solar-wind-hydro deficit"
    
    if low_wind and low_hydro:
        return "wind-hydro deficit"
    
    if low_solar and low_wind:
        return "solar-wind deficit"
    
    if low_hydro:
        return "hydro deficit"
    
    if low_wind:
        return "wind deficit"

    if high_demand:
        return "elevated demand"
    
    if low_solar:
        return "solar deficit"

    return "unclassified"

# -------------
# Run script
# -------------

df = {}
event_an = {i: [] for i in idx}

for i in idx:
    df[i] = pd.read_csv(
        f"{input_dir_ee}/identify_ee_{i}.csv", 
        sep=";", 
        keep_default_na=False,
        parse_dates=["start", "end"]
    )

for s in scenarios:

    p_all = {c: {} for c in carriers}
    
    for y in years:
        
        network = load_network(input_dir_n, s, y)

        if network is None:
            LOGGER.warning("Network unavailable: scenario %s, year %s", s, y)
            continue
        
        for c, cs in carriers.items():

            p_all[c][y] = calculate_p(network, cs)

    p_mean = {}
    p_std = {}

    for c in carriers:

        p = pd.concat(p_all[c].values())

        p_mean[c] = p.mean()
        p_std[c] = p.std()
    
    LOGGER.info(
        "Multiannual statistics calculated for %s scenario.", s
    )

    for i in idx:

        df_s = df[i].loc[
            df[i]["scenario"] == s
        ]

        for _, row in df_s.iterrows():
            
            y = row["year"]
            bus = row["bus"]
            start = row["start"]
            end = row["end"]

            out = row.to_dict()

            for c in carriers:

                if bus not in p_all[c][y].columns:
                    
                    out[c] = np.nan
                    
                    continue

                out[c] = calculate_anomaly(
                    p_all[c][y][bus],
                    start,
                    end,
                    p_mean[c][bus],
                    p_std[c][bus]
                )

            event_an[i].append(out)
        
        LOGGER.info(
            "Anomaly calculated for %s scenario.", s
        )
    
for i in idx:
    df_event_an = pd.DataFrame(event_an[i])

    cols = list(carriers.keys())
    df_event_an[cols] = df_event_an[cols].fillna(0)

    # Classify event regimes
    df_event_an["regime"] = df_event_an.apply(
        classify_regime,
        axis=1,
        cutoff=0.001
    )

    # Calculate regime frequency
    df_event_an["frequency"] = df_event_an["duration"] / (48 * hours) * 100

    df_event_an.to_csv(f"{output_dir}/characterise_ee_{i}.csv", index=False, sep=";")
    LOGGER.info("Extreme events characterised.")
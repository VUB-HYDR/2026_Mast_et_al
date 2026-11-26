import pypsa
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
scenarios = [
      "Baseline", 
      "FullRegionalMD", 
      "FullContinentalMD"
]
base_dir = Path(__file__).resolve().parent
input_dir = os.path.join(base_dir, "outputs/02_solve_network")
output_dir = os.path.join(base_dir, "outputs/03_extreme_event_identification")

dict_pp = {
    # SAPP
    'AO': 'SAPP', 'BW': 'SAPP', "SZ": "SAPP", 'LS': 'SAPP', 'MW': 'SAPP', "MZ": "SAPP", 'NA': 'SAPP', "ZA": "SAPP", 
    "ZM": "SAPP", "ZW": "SAPP", 

    # EAPP
    'BI': 'EAPP', 'DJ': 'EAPP', 'EG': 'EAPP', "ET": "EAPP", 'KE': 'EAPP', 'RW': 'EAPP', "SO": "EAPP", "SS": "EAPP", 
    "SD": "EAPP", "TZ": "EAPP", "UG": "EAPP", "ER": "EAPP",

    # WAPP
    "BJ": "WAPP", "BF": "WAPP", 'CI': 'WAPP', "GM": "WAPP", "GH": "WAPP", "GN": "WAPP", 'GW': 'WAPP', "LR": "WAPP", 
    "ML": "WAPP", "NE": "WAPP", "NG": "WAPP", "SN": "WAPP", "SL": "WAPP", "TG": "WAPP",

    # CAPP
    'CM': 'CAPP', "CF": "CAPP", 'TD': 'CAPP', "CG": "CAPP", "CD": "CAPP", "GQ": "CAPP", "GA": "CAPP",

    # COMELEC
    'DZ': 'COMELEC', 'LY': 'COMELEC', 'TN': 'COMELEC', 'MR': 'COMELEC', 'MA': 'COMELEC'
}

bins = [0, 24, 168, 8784]
labels = ["daily", "weekly", "monthly"]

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

def calculate_ued(network):
    """
    Calculate the unmet electricity demand (UED).

    UED is derived from generator dispatch with 'load shedding' carrier.
    """

    ued = network.generators_t.p.T.groupby([network.generators.carrier, network.generators.bus]).sum().T["load shedding"]
    ued = ued.loc[:, (ued != 0).any(axis=0)]

    return ued

def calculate_load(network):
    """
    Calculate the electricity demand.
    """

    load = network.loads_t.p_set
    
    return load

def calculate_sp(network):
    """
    Calculate the shadow price (SP).
    
    This is the additional cost of supplying one additional unit of electricity ($/MWh).
    """

    sp = network.buses_t.marginal_price

    return sp

def calculate_or(network, bus, max_load):
    """
    Calculate the operating reserve (%).

    ores = 100 * (unused dispatchable capacity / max_load)

    """

    excl = ["wind", "solar", "ror", "load shedding"]

    p_max_pu = network.generators.groupby("carrier").p_max_pu.mean()

    p_nom = (
        network.statistics.installed_capacity(
            comps="Generator",
            groupby=["bus", "carrier"]
        )[bus]
        .drop(index=excl, errors="ignore")
    )

    p_nom_max = p_nom * p_max_pu

    p = (
        network.statistics.energy_balance(
            aggregate_time=False, 
            comps="Generator", 
            groupby=["bus","carrier"]
        )
        .T[bus]
        .drop(columns=excl, errors="ignore")
        .fillna(0)
    )

    ores = ((p_nom_max - p).sum(axis=1) / max_load) * 100

    return ores

def extract_ee(mask):
    """
    Extract contiguous extreme events from Boolean mask.
    """

    mask = mask.fillna(False)

    starts = mask & ~mask.shift(1, fill_value=False)
    ends = mask & ~mask.shift(-1, fill_value=False)

    events = list(zip(mask.index[starts], mask.index[ends]))
    
    return events

def characterise_ee(idx, series, events, s, y, bus, ores=None):
    """
    Characterise extreme events.

    Build a DataFrame with event metrics:
    - event_id
    - start
    - end
    - duration
    - capacity deficit (MW) (ued)
    - generation deficit (MWh) (ued)
    - operating reserve (%) (sp)
    """

    rows = []

    for k, (start, end) in enumerate(events, start=1):
        
        values = series.loc[start:end]

        row = {
            "event_id": f"{s}_{y}_{bus}_{k:03d}",
            "scenario": s,
            "year": y,
            "bus": bus,
            "power_pool": dict_pp.get(bus),
            "start": start,
            "end": end,
            "duration": len(values),
        }

        if idx == "ued":
            row.update({
                "capacity_deficit": float(values.max()),
                "generation_deficit": float(values.sum()),
            })
        
        elif idx == "sp":
            row.update({
                "operating_reserve": ores.loc[start:end].mean(),
            })
        
        rows.append(row)
        
    return pd.DataFrame(rows)

# -------------
# Run script
# -------------

max_load = {}

fs = []
fs_sp = []

for s in scenarios:
    
    n = {}
    ued = {}
    sp = {}

    max_load_y = []

    ued_buses = set()

    for y in years:
        
        n[y] = load_network(input_dir, s, y)

        if n[y] is None:
            LOGGER.warning("Network unavailable: scenario %s, year %s", s, y)
            continue

        # Calculate UED and buses with load shedding
        ued[y] = calculate_ued(n[y])
        ued_buses.update(ued[y].columns)
        
        # Calculate yearly maximum load per bus
        max_load_y.append(
            calculate_load(n[y]).max()
        )

        # Calculate SP
        sp[y] = calculate_sp(n[y])
    
    # Calculate maximum load per bus across all years
    max_load[s] = pd.concat(
        max_load_y, axis=1
    ).max(axis=1)

    # Calculate 99th percentile threshold for SP across all years
    th_sp = pd.concat(sp.values()).quantile(0.99)
    
    # Set threshold for SP to 1000 $/MWh for buses with load shedding
    for bus in ued_buses:
        th_sp.loc[bus] = 1e3
    
    for y in years:

        data = ued[y]
        data_sp = sp[y]

        for bus in data_sp.columns:

            # UED

            if bus in data.columns:

                series = data[bus]

                events = extract_ee(series > 0)
                
                if events:
                    events_df = characterise_ee(
                        "ued",
                        series, 
                        events,
                        s, 
                        y,
                        bus,
                    )

                    fs.append(events_df)

            # SP

            series = data_sp[bus]

            events_sp = extract_ee(series >= th_sp[bus])

            if events_sp:
                events_df = characterise_ee(
                    "sp",
                    series,
                    events_sp,
                    s, 
                    y,
                    bus,
                    calculate_or(n[y], bus, max_load[s][bus])
                )

                fs_sp.append(events_df)

df_all = pd.concat(fs, ignore_index=True)
df_all_sp = pd.concat(fs_sp, ignore_index=True) 

df_all = df_all[df_all["capacity_deficit"] >= 10e-10].copy()    # remove numerical noise

# Calculate normalised capacity deficit and generation deficit
df_all_n = df_all.copy()
df_all_n["n_capacity_deficit"] = df_all_n.apply(
    lambda row: (row["capacity_deficit"] / max_load[row["scenario"]][row["bus"]])*100,
    axis=1
)
df_all_n["n_generation_deficit"] = df_all_n.apply(
    lambda row: (row["generation_deficit"] / (max_load[row["scenario"]][row["bus"]]*8760))*100,
    axis=1
)

# Create duration bins
df_all_n["duration_bin"] = pd.cut(df_all_n["duration"], bins=bins, labels=labels)
df_all_n["duration_bin"] = pd.Categorical(df_all_n["duration_bin"],categories=labels,ordered=True)

df_all_sp["duration_bin"] = pd.cut(df_all_sp["duration"], bins=bins, labels=labels)
df_all_sp["duration_bin"] = pd.Categorical(df_all_sp["duration_bin"],categories=labels,ordered=True)

# Filter SP events with operating reserve <= 25%
df_all_sp_25 = df_all_sp[df_all_sp.operating_reserve <= 25].copy()

os.makedirs(output_dir, exist_ok=True)

df_all_n.to_csv(f"{output_dir}/identify_ee_ued.csv", index=False, sep=";")
df_all_sp_25.to_csv(f"{output_dir}/identify_ee_sp.csv", index=False, sep=";")
LOGGER.info("Extreme events identified.")
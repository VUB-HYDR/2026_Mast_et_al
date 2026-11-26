import pypsa
import pandas as pd
import numpy as np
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
input_dir_n = os.path.join(base_dir, "outputs", "02_solve_network")
input_dir_e = os.path.join(base_dir, "outputs", "04_extreme_event_characterisation")
output_dir = os.path.join(base_dir, "outputs", "05_trade_response")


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

def calculate_imports(n, bus):
    """
    Calculate the hourly imports (MW) for a bus.
    """

    import_links = n.links[
        (n.links.bus1 == bus)
    ].index

    imports = -n.links_t.p1[import_links].fillna(0)

    return imports.sum(axis=1)

def calculate_exports(n, bus):
    """
    Calculate the hourly exports (MW) for a bus.
    """

    export_links = n.links[
        (n.links.bus0 == bus)
    ].index

    exports = n.links_t.p0[export_links].fillna(0)

    return exports.sum(axis=1)

def trade_status(net_trade):
    """
    Classify a bus as net importer or net exporter.
    """
    if net_trade > 0:
        return "net importer"
    
    elif net_trade < 0:
        return "net exporter"
    
    return np.nan

def trade_response(normal, extreme, net_trade_change_MW):
    """
    Classify the trade response between normal and extreme events.
    """

    if (
        normal == "net importer"
        and extreme == "net importer"
        and net_trade_change_MW > 0
    ):
        trade_response = "increased import"

    elif (
        normal == "net importer"
        and extreme == "net importer"
        and net_trade_change_MW < 0
    ):
        trade_response = "reduced import"

    elif (
        normal == "net importer"
        and extreme == "net exporter"
    ):
        trade_response = "import-to-export reversal"

    elif (
        normal == "net exporter"
        and extreme == "net exporter"
        and net_trade_change_MW > 0
    ):
        trade_response = "reduced export"

    elif (
        normal == "net exporter"
        and extreme == "net exporter"
        and net_trade_change_MW < 0
    ):
        trade_response = "increased export"

    elif (
        normal == "net exporter"
        and extreme == "net importer"
    ):
        trade_response = "export-to-import reversal"

    else:
        trade_response = np.nan

    return trade_response

results = []

df = pd.read_csv(
    f"{input_dir_e}\\characterise_ee_sp.csv",
    sep=";",
    keep_default_na=False,
    parse_dates=["start", "end"]
)

df = df.loc[
    df["regime"] != "unclassified"
].copy()

for s in scenarios:

    df_s = df.loc[df["scenario"] == s]

    buses = df_s["bus"].dropna().unique()

    regimes = {
        bus: df_s.loc[
            df_s["bus"] == bus, "regime"
        ].unique()
        for bus in buses
    }

    normal_net_trade = {
        bus: []
        for bus in buses
    }

    extreme_net_trade = {
        bus: {regime: [] for regime in regimes[bus]}
        for bus in buses
    }

    for y in years:

        network = load_network(input_dir_n, s, y)

        if network is None:
            LOGGER.warning("Network unavailable: scenario %s, year %s", s, y)
            continue

        # Select events for this year 
        df_y = df_s.loc[df_s["year"] == y]

        for bus in buses:

            imports = calculate_imports(network, bus)
            exports = calculate_exports(network, bus)

            net_trade = imports - exports

            # Select events for this bus
            df_bus = df_y.loc[df_y["bus"] == bus]

            # Create masks for normal and extreme events
            mask = pd.Series(False, index=net_trade.index)
            for _,row in df_bus.iterrows():

                start = row["start"]
                end = row["end"]

                mask.loc[start:end] = True

            normal_net_trade[bus].append(
                net_trade.loc[~mask]
            )

            for regime in regimes[bus]:

                df_regime = df_bus.loc[
                    df_bus["regime"] == regime
                ]

                mask = pd.Series(False, index=net_trade.index)
                for _,row in df_regime.iterrows():

                    start = row["start"]
                    end = row["end"]

                    mask.loc[start:end] = True

                extreme_net_trade[bus][regime].append(
                    net_trade.loc[mask]
                )
    
    for bus in buses:

        normal_net_trade_all = pd.concat(
            normal_net_trade[bus]
        )

        mean_normal_net_trade_MW = (
            normal_net_trade_all.mean()
        )

        for regime in regimes[bus]:

            extreme_net_trade_all = pd.concat(
                extreme_net_trade[bus][regime]
            )

            mean_extreme_net_trade_MW = (
                extreme_net_trade_all.mean()
            )

            net_trade_change_MW = (
                mean_extreme_net_trade_MW
                - mean_normal_net_trade_MW
            )

            results.append({
                "scenario": s,
                "bus": bus,
                "regime": regime,
                "normal_trade": trade_status(mean_normal_net_trade_MW),
                "mean_normal_net_trade_MW": mean_normal_net_trade_MW,
                "extreme_trade": trade_status(mean_extreme_net_trade_MW),
                "mean_extreme_net_trade_MW": mean_extreme_net_trade_MW,
                "trade_response": trade_response(
                    trade_status(mean_normal_net_trade_MW),
                    trade_status(mean_extreme_net_trade_MW),
                    net_trade_change_MW
                ),
                "net_trade_change_MW": net_trade_change_MW,
            })

df_results = pd.DataFrame(results)

# Calculate regime frequency
regime_frequency = (
    df
    .groupby(["scenario", "bus", "regime"])["frequency"]
    .sum()
    .reset_index()
)

df_results = df_results.merge(
    regime_frequency,
    on=["scenario", "bus", "regime"],
    how="left"
)

os.makedirs(output_dir, exist_ok=True)

df_results.to_csv(
    f"{output_dir}\\trade_response.csv",
    index=False,
    sep=";"
)
LOGGER.info("Trade response determined")
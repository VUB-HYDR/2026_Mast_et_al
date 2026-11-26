import pypsa
import os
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

s = "Baseline"
y = 2000
solver = "highs"
base_dir = Path(__file__).resolve().parent
input_dir = os.path.join(base_dir, f"outputs/01_create_network/{s}")
output_dir = os.path.join(base_dir, f"outputs/02_solve_network/{s}")

# -------------
# Functions
# -------------

def add_lower_sos_constraint(n):

    # sos variable
    res_units = n.storage_units.index[n.storage_units.carrier == "res"]
    sos = n.model.variables["StorageUnit-state_of_charge"].sel(name=res_units)

    p_nom = n.storage_units.p_nom[res_units]
    max_hours = n.storage_units.max_hours[res_units]
    lsos = p_nom * max_hours * 0.20


    n.model.add_constraints(sos >= lsos, name="StorageUnit-minimum_soc")

def extra_functionality(n, snapshots):
    add_lower_sos_constraint(n)

# -------------
# Run script
# -------------

n = pypsa.Network(f"{input_dir}/{s}_{y}.nc")

status, condition = n.optimize(
    solver_name=solver, 
    solver_options={"Threads": 4},
    assign_all_duals=True, 
    extra_functionality=extra_functionality)

if condition in ["infeasible", "infeasible_or_unbounded"]:
    n.model.print_infeasibilities()
    raise RuntimeError("Model infeasible")

elif condition != "optimal":
    raise RuntimeError(f"Optimization failed: {status}, {condition}")

else:
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Export solved network to NetCDF
    n.export_to_netcdf(f"{output_dir}/{s}_{y}.nc")
    LOGGER.info(f"Network solved {s} {y}")


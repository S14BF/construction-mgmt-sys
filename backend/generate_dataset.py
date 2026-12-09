"""Generate the rate-based synthetic construction cost dataset.

All assumptions live in rates_config.json. The data is SYNTHETIC: it encodes the
assumptions in that file plus random noise. It is not real project data.
Run:  python generate_dataset.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
cfg = json.loads((HERE / "rates_config.json").read_text())
s = cfg["sampling"]
rng = np.random.default_rng(s["seed"])
n = s["n_rows"]


def pick(probs: dict, size: int):
    return rng.choice(list(probs), size=size, p=list(probs.values()))


types = pick(s["type_probs"], n)
quality = pick(s["quality_probs"], n)
location = pick(s["location_probs"], n)

area = rng.lognormal(np.log(s["area_median_sqft"]), s["area_sigma_log"], n)
area = np.clip(area, s["area_min"], s["area_max"])
area = (np.round(area / 10) * 10).astype(int)

floors = np.array([
    rng.choice(s["floors_by_type"][t]["values"], p=s["floors_by_type"][t]["probs"])
    for t in types
])

base = np.array([cfg["base_rates_inr_per_sqft"][t][q] for t, q in zip(types, quality)])
loc_m = np.array([cfg["location_multiplier"][l] for l in location])

fe = cfg["floor_effect"]
floor_m = 1 + fe["extra_cost_per_additional_floor"] * np.maximum(floors - fe["free_floors"], 0)

ae = cfg["area_scale_effect"]
area_m = np.clip((area / ae["reference_area_sqft"]) ** ae["exponent"], ae["min_factor"], ae["max_factor"])

noise = rng.lognormal(0, cfg["noise_sigma_lognormal"], n)

cost_per_sqft = base * loc_m * floor_m * area_m * noise
total = np.round(cost_per_sqft * area / 1000) * 1000

df = pd.DataFrame({
    "Area": area, "Floors": floors, "Location": location,
    "Quality": quality, "Type": types,
    "CostPerSqFt": np.round(cost_per_sqft, 2), "TotalCost": total.astype(np.int64),
})
out = HERE / "construction_cost_dataset.csv"
df.to_csv(out, index=False)
print(f"Wrote {len(df)} rows to {out.name}")
print(df.groupby(["Type", "Quality"])["CostPerSqFt"].mean().round(0).unstack())

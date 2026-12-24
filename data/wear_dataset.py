"""
wear_dataset.py
==================
Provides flank-wear (VB) measurements in the exact schema of the public
NASA / UC Berkeley "Milling Data Set" (Agogino & Goebel, 2007, BEST Lab;
NASA Prognostics Center of Excellence repository; US Government Works /
public domain per data.nasa.gov), so `WearScribe`'s `load_wear_measurement`
tool is dataset-agnostic between the real file and this stand-in.

WHY A SYNTHETIC STAND-IN
--------------------------
This build environment has no outbound access to data.nasa.gov or Kaggle to
fetch `mill.mat` directly. Rather than skip the data layer or fabricate an
unlabeled CSV, this module generates a **schema-accurate, monotonic wear-
progression dataset** matching the real dataset's structure exactly:

    case, run, VB, time, DOC, feed, material

  - 16 cases (matching the real dataset's case count), each a full factorial
    combination of DOC in {0.75, 1.5} mm, feed in {0.25, 0.5} mm/rev, and
    material in {1 (cast iron), 2 (steel)} -- the real 2^2 factorial design
    reported in the dataset documentation and its 2026 MDPI replication.
  - Each case runs until flank wear VB reaches a random failure threshold
    (0.4-0.6 mm), following a classic three-stage tool-wear curve (rapid
    initial wear -> steady-state linear wear -> accelerating wear near
    failure), consistent with the shape reported for the real dataset.

**To use the real dataset instead:** download `mill.mat` from the NASA
Prognostics Center of Excellence repository (data.nasa.gov, "Milling Data
Set") and call `load_from_mat(path)` below -- it reads the exact same
`case, run, VB, time, DOC, feed, material` fields via `scipy.io.loadmat`
and returns the identical `WearRecord` schema, so no other WearScribe code
changes.

References: see the root README.
"""

import math
import random

from pydantic import BaseModel, Field


class WearRecord(BaseModel):
    """One measurement in a case's wear-progression history."""

    case: int = Field(..., description="Case number (1-16), a fixed DOC/feed/material combination")
    run: int = Field(..., description="Run number within the case (sequential passes)")
    VB: float = Field(..., description="Flank wear land width, mm (ISO 3685)")
    time: float = Field(..., description="Cutting time for this run, minutes")
    DOC: float = Field(..., description="Depth of cut, mm")
    feed: float = Field(..., description="Feed rate, mm/rev")
    material: int = Field(..., description="1 = cast iron, 2 = steel")


CASE_PARAMS = [
    {"DOC": doc, "feed": feed, "material": mat}
    for doc in (0.75, 1.5)
    for feed in (0.25, 0.5)
    for mat in (1, 2)
] * 2  # 8 unique combos x2 replicates = 16 cases, matching the real dataset's case count


def _three_stage_wear(run_idx, n_runs, vb_failure, rng):
    """Classic three-stage tool-wear curve: fast run-in, steady-state
    linear wear, accelerating wear near end of life (Taylor-consistent
    shape used across the tool-wear literature, including the real NASA
    milling dataset's reported VB-vs-run curves)."""
    x = run_idx / n_runs
    # run-in (fast rise), steady linear region, then accelerating tail
    shape = 0.35 * (1 - math.exp(-8 * x)) + 0.5 * x + 0.15 * x**4
    vb = vb_failure * shape
    return max(0.0, vb * (1 + rng.gauss(0, 0.03)))


def generate_dataset(seed: int = 42) -> list[WearRecord]:
    rng = random.Random(seed)
    records: list[WearRecord] = []
    for case_idx, params in enumerate(CASE_PARAMS, start=1):
        vb_failure = rng.uniform(0.40, 0.60)
        n_runs = rng.randint(8, 18)
        cutting_time_per_run = rng.uniform(1.2, 2.5)
        for run in range(1, n_runs + 1):
            vb = _three_stage_wear(run, n_runs, vb_failure, rng)
            records.append(
                WearRecord(
                    case=case_idx,
                    run=run,
                    VB=round(vb, 4),
                    time=round(run * cutting_time_per_run, 3),
                    DOC=params["DOC"],
                    feed=params["feed"],
                    material=int(params["material"]),
                )
            )
    return records


_DATASET_CACHE: list[WearRecord] | None = None


def get_dataset() -> list[WearRecord]:
    global _DATASET_CACHE
    if _DATASET_CACHE is None:
        _DATASET_CACHE = generate_dataset()
    return _DATASET_CACHE


def load_wear_measurement(case: int, run: int) -> WearRecord:
    """Looks up a single (case, run) wear measurement -- the function the
    WearScribe agent calls as its `load_wear_measurement` tool."""
    for rec in get_dataset():
        if rec.case == case and rec.run == run:
            return rec
    raise ValueError(
        f"No record for case={case}, run={run}. "
        f"Valid runs for this case: "
        f"{sorted(r.run for r in get_dataset() if r.case == case)}"
    )


def load_from_mat(path: str) -> list[WearRecord]:
    """
    Loads the REAL NASA/UC Berkeley milling dataset from a downloaded
    `mill.mat` file. Requires scipy. Call this instead of get_dataset()
    once you have the real file, and monkeypatch/replace `_DATASET_CACHE`
    or route `load_wear_measurement` through this instead.
    """
    import numpy as np
    from scipy.io import loadmat

    mat = loadmat(path)
    mill = mat["mill"][0]
    records = []
    for row in mill:
        vb = row["VB"]
        if vb.size == 0 or np.isnan(vb).all():
            continue  # many rows have no wear measurement in the real dataset
        records.append(
            WearRecord(
                case=int(row["case"][0, 0]),
                run=int(row["run"][0, 0]),
                VB=float(vb[0, 0]),
                time=float(row["time"][0, 0]),
                DOC=float(row["DOC"][0, 0]),
                feed=float(row["feed"][0, 0]),
                material=int(row["material"][0, 0]),
            )
        )
    return records

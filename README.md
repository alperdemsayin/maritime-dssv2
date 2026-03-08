# Maritime Fuel Route Optimizer — DSS

## Files

| File | Purpose |
|------|---------|
| `app.py` | Streamlit dashboard (run this) |
| `solver.py` | MILP solver — OR-Tools SCIP, returns structured results |
| `structers.py` | `Plant` and `Ship` dataclasses |
| `requirements.txt` | Python dependencies |

## Quick Start

```bash
# 1. Install dependencies  (do once)
pip install -r requirements.txt

# 2. Launch dashboard
streamlit run app.py
```

Then open http://localhost:8501 in your browser.

## Usage

1. **Sidebar** — enter vessel parameters, plant data, distance matrix
2. Click **▶ RUN OPTIMIZER**
3. Results appear across 4 tabs:
   - **📍 Route** — circular route diagram + active arc table
   - **📦 Deliveries** — arrival times, consumed/delivered tonnage, on-time status, inventory chart
   - **💰 Cost Breakdown** — donut chart + itemised charter / empty-fuel / cargo-fuel
   - **🔩 Technical** — α/β coefficients, effective deadlines, solver stats

## Architecture

```
app.py
 └── solver.py          ← exact MILP (OR-Tools SCIP)
      └── structers.py  ← Plant / Ship dataclasses
```

`solver.py` contains the identical MILP formulation from `main.py`,
refactored to return a dict instead of printing to stdout.

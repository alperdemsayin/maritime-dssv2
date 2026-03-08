"""
solver.py  —  MILP solver for the Maritime Inventory Routing Problem.
Identical logic to main.py, but returns a structured dict instead of printing.
"""

import time
from typing import List
from ortools.linear_solver import pywraplp
from structers import Plant, Ship


# ──────────────────────────────────────────────────────────────────────────────
# Pre-processing  (same as main.py)
# ──────────────────────────────────────────────────────────────────────────────

def preprocess(plants: List[Plant], ship: Ship, dist):
    n     = len(plants)
    depot = 0
    dummy = n + 1
    C     = list(range(1, n + 1))
    V     = [depot] + C + [dummy]

    t = [[dist[i][j] / ship.speed for j in range(n + 2)]
         for i in range(n + 2)]

    gap   = {}
    alpha = {}
    beta  = {}
    eff_l = {}

    for idx, p in enumerate(plants, start=1):
        gap[idx]   = p.cap - p.init_stock
        alpha[idx] = ship.prep_time + gap[idx] / ship.pump_rate
        beta[idx]  = p.cons_rate / ship.pump_rate
        nat_dl     = p.init_stock / p.cons_rate
        eff_l[idx] = min(p.deadline, nat_dl)

    Q = sum(gap[i] + plants[i - 1].cons_rate * plants[i - 1].deadline for i in C)
    M = 9999

    return dict(
        n=n, depot=depot, dummy=dummy, C=C, V=V,
        t=t, gap=gap, alpha=alpha, beta=beta, eff_l=eff_l,
        Q=Q, M=M,
    )


# ──────────────────────────────────────────────────────────────────────────────
# Solver
# ──────────────────────────────────────────────────────────────────────────────

def run_solver(plants: List[Plant], ship: Ship, dist):
    """
    Solve the MIRP MILP with OR-Tools SCIP.
    Returns a result dict on success, or a plain error string on failure.
    """
    pre   = preprocess(plants, ship, dist)
    V, C  = pre["V"], pre["C"]
    depot = pre["depot"]
    dummy = pre["dummy"]
    t     = pre["t"]
    alpha = pre["alpha"]
    beta  = pre["beta"]
    gap   = pre["gap"]
    Q     = pre["Q"]
    M     = pre["M"]

    solver = (pywraplp.Solver.CreateSolver("SCIP") or
              pywraplp.Solver.CreateSolver("CBC"))
    if solver is None:
        return "Could not initialise OR-Tools solver (SCIP/CBC unavailable)."

    INF = solver.infinity()

    # ── Decision variables ────────────────────────────────────────────────────
    x = {(i, j): solver.BoolVar(f"x_{i}_{j}") for i in V for j in V}
    u = {i: solver.NumVar(0, INF, f"u_{i}") for i in V}
    f = {(i, j): solver.NumVar(0, INF, f"f_{i}_{j}") for i in V for j in V}

    # ── Objective ─────────────────────────────────────────────────────────────
    charter_cost = ship.charter_rate * u[dummy]
    empty_fuel   = solver.Sum(
        ship.fuel_cost * dist[i][j] * ship.empty_weight * x[i, j]
        for i in V for j in V if dist[i][j] > 0
    )
    cargo_fuel   = solver.Sum(
        ship.fuel_cost * dist[i][j] * f[i, j]
        for i in V for j in V if dist[i][j] > 0
    )
    solver.Minimize(charter_cost + empty_fuel + cargo_fuel)

    # ── Constraints ───────────────────────────────────────────────────────────
    # (1) Depart depot exactly once
    solver.Add(solver.Sum(x[depot, j] for j in C) == 1)

    # (2) Arrive at dummy exactly once
    solver.Add(solver.Sum(x[i, dummy] for i in C) == 1)

    # (3) Flow conservation at each plant
    for j in C:
        solver.Add(
            solver.Sum(x[i, j] for i in V if i != j and i != dummy) ==
            solver.Sum(x[j, k] for k in V if k != j and k != depot)
        )

    # (4) Time tracking + MTZ subtour elimination
    valid_arcs = [(i, j) for i in V for j in V
                  if i != dummy and j != depot and i != j]
    for i, j in valid_arcs:
        a = alpha.get(i, 0.0)
        b = beta.get(i,  0.0)
        solver.Add((1 + b) * u[i] + a + t[i][j] - M * (1 - x[i, j]) <= u[j])

    # (5) Inventory balance
    for i in C:
        solver.Add(
            solver.Sum(f[k, i] for k in V) -
            solver.Sum(f[i, j] for j in V) -
            plants[i - 1].cons_rate * u[i] == gap[i]
        )

    # (6) Ship cargo capacity
    for i in V:
        for j in V:
            solver.Add(f[i, j] <= Q * x[i, j])

    # (7) External deadline
    for i in C:
        solver.Add(u[i] <= plants[i - 1].deadline)

    # (8) Internal deadline (no stock-out)
    for i in C:
        solver.Add(plants[i - 1].cons_rate * u[i] <= plants[i - 1].init_stock)

    # (9) Clock starts at depot
    solver.Add(u[depot] == 0)

    # Structural fixings
    for i in V: solver.Add(x[i, i]     == 0)
    for j in V: solver.Add(x[dummy, j] == 0)
    for i in V: solver.Add(x[i, depot] == 0)

    # ── Solve ─────────────────────────────────────────────────────────────────
    solver.SetTimeLimit(60_000)
    t0     = time.time()
    status = solver.Solve()
    elapsed = round(time.time() - t0, 2)

    if status not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        return f"No feasible solution found (solver status code {status})."

    tag = ("OPTIMAL" if status == pywraplp.Solver.OPTIMAL
           else "FEASIBLE (not proven optimal)")

    def label(i):
        if i == depot: return "Depot"
        if i == dummy: return "End"
        return plants[i - 1].name

    # ── Reconstruct route ─────────────────────────────────────────────────────
    route_nodes, cur = [depot], depot
    while cur != dummy:
        nxt = next(j for j in V if x[cur, j].solution_value() > 0.5)
        route_nodes.append(nxt)
        cur = nxt
    route_labels = [label(n) for n in route_nodes]

    # ── Delivery table ────────────────────────────────────────────────────────
    deliveries = []
    for i in C:
        p         = plants[i - 1]
        arr       = u[i].solution_value()
        consumed  = p.cons_rate * arr
        delivered = gap[i] + consumed
        deliveries.append({
            "Plant":          p.name,
            "Arrival (hr)":   round(arr,       3),
            "Deadline (hr)":  p.deadline,
            "Init Stock (T)": p.init_stock,
            "Consumed (T)":   round(consumed,  3),
            "Delivered (T)":  round(delivered, 3),
            "Final Stock (T)":p.cap,
            "On Time":        arr <= pre["eff_l"][i],
        })

    # ── Cost breakdown ────────────────────────────────────────────────────────
    charter_val  = ship.charter_rate * u[dummy].solution_value()
    empty_f_val  = sum(
        ship.fuel_cost * dist[i][j] * ship.empty_weight * x[i, j].solution_value()
        for i in V for j in V
    )
    cargo_f_val  = sum(
        ship.fuel_cost * dist[i][j] * f[i, j].solution_value()
        for i in V for j in V
    )
    total_cost = charter_val + empty_f_val + cargo_f_val

    # ── Active arcs ───────────────────────────────────────────────────────────
    arcs = [
        {
            "From":             label(i),
            "To":               label(j),
            "Dist (NM)":        dist[i][j],
            "Fuel on Board (T)":round(f[i, j].solution_value(), 2),
        }
        for i in V for j in V if x[i, j].solution_value() > 0.5
    ]

    return {
        "status":       tag,
        "elapsed":      elapsed,
        "total_cost":   total_cost,
        "charter":      charter_val,
        "empty_fuel":   empty_f_val,
        "cargo_fuel":   cargo_f_val,
        "voyage_time":  u[dummy].solution_value(),
        "route_nodes":  route_nodes,
        "route_labels": route_labels,
        "deliveries":   deliveries,
        "arcs":         arcs,
        "n_vars":       solver.NumVariables(),
        "n_cons":       solver.NumConstraints(),
        "Q":            Q,
        "pre":          pre,
    }

from dataclasses import dataclass

@dataclass
class Plant:
    """One fuel plant (customer node)."""
    name       : str
    cap        : float   # CAP_i  — tank capacity (Ton)
    init_stock : float   # I_i^0  — fuel at t=0 (Ton)
    cons_rate  : float   # CR_i   — consumption rate (Ton/hr)
    deadline   : float   # l_i    — hard arrival deadline (hr)


@dataclass
class Ship:
    """Vessel parameters."""
    empty_weight : float   # w    — empty deadweight (Ton)
    pump_rate    : float   # PR   — discharge rate (Ton/hr)
    prep_time    : float   # PREP — setup time per visit (hr)
    charter_rate : float   # F*   — hourly operating cost ($/hr)
    fuel_cost    : float   # c    — fuel cost ($/Ton-NM)
    speed        : float   # v    — speed (NM/hr)

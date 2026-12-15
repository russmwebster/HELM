
# helm/cli/open_cmd.py
# helm open -- evaluate specific contracts for a new position
#
# Stage 4 of the HELM workflow:
#   watchlist -> screen -> scan -> OPEN
#
# Given a ticker and strategy, pulls the options chain for the target DTE range,
# scores each contract on delta, OI, spread%, and theta, and presents a ranked
# table of the best contracts to open.
#
# Spread % is evaluated HERE at the specific strike level -- not in helm screen.
#
# Usage:
#   helm open ANET CSP              Evaluate CSP contracts for ANET
#   helm open ANET CSP --dte 45     Target 45 DTE (default: 30-45)
#   helm open ANET LONG_CALL        Evaluate long call contracts
#   helm open ANET CSP --top 5      Show top 5 contracts

import os
import sys
import math
import logging
import warnings
from pathlib import Path
from datetime import date, datetime
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

logging.getLogger("ib_insync").setLevel(logging.CRITICAL)
logging.getLogger("asyncio").setLevel(logging.CRITICAL)
logging.getLogger("yfinance").setLevel(logging.CRITICAL)
warnings.filterwarnings("ignore")

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Confirm
from rich import box

from helm.config import get_active_account
from helm.db import get_conn
from helm.strategies import resolve_strategy
from helm.chainval import oi_int
from helm.risk_cap import RISK_CAP_PER_TRADE

console = Console()

# ── HELM-101 s84: buy-side constants ──────────────────────────────────────────
# The single-leg debit family. Kept separate from the router's LONG_DEBIT_FAMILY
# so the open layer can gate contracts without importing the decision core.
LONG_SINGLE_FAMILY = ("LONG_CALL", "LONG_PUT")
LONG_SPREAD_PCT_MAX = 5.0    # relative spread is the binding liquidity control
# s133 (2026-10-23, Russ): `helm open ... --max-spread N` replaces the 5% for ONE
# CLI run (real-book selection by hand). Set only by run(); the board and the paper
# booker never set it, so their limit stays LONG_SPREAD_PCT_MAX. A booking made
# under it carries a SPREAD LIMIT OVERRIDE note so studies can split it out.
_LONG_SPREAD_OVERRIDE = None


def _long_spread_max():
    return _LONG_SPREAD_OVERRIDE if _LONG_SPREAD_OVERRIDE is not None else LONG_SPREAD_PCT_MAX
LONG_BE_MOVE_MAX = 1.0       # breakeven may not exceed a 1-sigma move
LONG_OPTION_TARGET = RISK_CAP_PER_TRADE  # W160 (s122): one shared cap, not a
                                          # second constant that can drift from it
LONG_STOP_FRACTION = 0.5     # CATASTROPHE_STOP at -50% halves risk per ticket

# ── Strategy configuration ────────────────────────────────────────────────────

STRATEGY_CONFIG = {
    "CSP": {
        "option_type": "PUT",
        "direction": "SHORT",
        "delta_min": 0.15,
        "delta_max": 0.40,
        "delta_sweet": (0.25, 0.35),
        "dte_min": 21,
        "dte_max": 50,
        "label": "Cash-Secured Put",
    },
    "COVERED_CALL": {
        "option_type": "CALL",
        "direction": "SHORT",
        "delta_min": 0.20,
        "delta_max": 0.45,
        "delta_sweet": (0.25, 0.35),
        "dte_min": 21,
        "dte_max": 50,
        "label": "Covered Call",
    },
    "LONG_CALL": {
        "option_type": "CALL",
        "direction": "LONG",
        # HELM-101 §3 (s82): stock-replacement shape. ITM avoids the lottery-ticket
        # overpricing documented for OTM calls (Boyer & Vorkink; Bali & Murray) and
        # cuts theta drag; the longer window gives the directional thesis time.
        "delta_min": 0.65,
        "delta_max": 0.85,
        "delta_sweet": (0.70, 0.80),
        "dte_min": 90,
        "dte_max": 180,
        "label": "Long Call",
    },
    "LONG_PUT": {
        "option_type": "PUT",
        "direction": "LONG",
        "delta_min": 0.30,
        "delta_max": 0.70,
        "delta_sweet": (0.40, 0.60),
        "dte_min": 30,
        "dte_max": 90,
        "label": "Long Put",
    },
    "BULL_PUT_SPREAD": {
        "option_type": "PUT",
        "direction": "SHORT",
        "delta_min": 0.15,
        "delta_max": 0.40,
        "delta_sweet": (0.20, 0.35),
        "dte_min": 21,
        "dte_max": 56,
        "label": "Bull Put Spread",
        "is_spread": True,
        "spread_widths": [5, 10, 15, 20, 25],  # $ widths to evaluate
    },
    "BEAR_CALL_SPREAD": {
        "option_type": "CALL",
        "direction": "SHORT",
        "delta_min": 0.15,
        "delta_max": 0.40,
        "delta_sweet": (0.20, 0.35),
        "dte_min": 21,
        "dte_max": 56,
        "label": "Bear Call Spread",
        "is_spread": True,
        "spread_widths": [5, 10, 15, 20, 25],
    },
    "BEAR_PUT_SPREAD": {
        "option_type": "PUT",
        "direction": "LONG",       # buy the higher strike put (debit)
        "delta_min": 0.30,
        "delta_max": 0.60,
        "delta_sweet": (0.40, 0.55),
        "dte_min": 30,
        "dte_max": 90,
        "dte_sweet": 60,
        "label": "Bear Put Spread",
        "is_debit_spread": True,
        "spread_widths": [5, 10, 15, 20, 25],
    },
    "LONG_STRADDLE": {
        "option_type": "BOTH",     # buy ATM call + ATM put
        "direction": "LONG",
        "delta_min": 0.40,
        "delta_max": 0.60,
        "delta_sweet": 0.50,
        "dte_min": 30,
        "dte_max": 90,
        "dte_sweet": 45,
        "label": "Long Straddle",
        "is_straddle": True,
    },
    "BULL_CALL_SPREAD": {
        "option_type": "CALL",
        "direction": "LONG",       # buy the lower strike call (debit)
        "delta_min": 0.30,
        "delta_max": 0.60,
        "delta_sweet": (0.40, 0.55),
        "dte_min": 30,
        "dte_max": 90,
        "dte_sweet": 60,
        "label": "Bull Call Spread",
        "is_debit_spread": True,
        "spread_widths": [5, 10, 15, 20, 25],
    },
    "IRON_CONDOR": {
        "option_type": "BOTH",
        "direction": "SHORT",
        "delta_min": 0.15,
        "delta_max": 0.20,
        "delta_sweet": (0.16, 0.18),
        "dte_min": 30,
        "dte_max": 45,
        "label": "Iron Condor",
        "is_condor": True,
        "spread_widths": [5, 10, 15, 20],
    },
    "PMCC": {
        "option_type": "CALL",
        "label": "Poor Man's Covered Call (PMCC)",
        "is_pmcc": True,
        "short_dte_min": 21, "short_dte_max": 45, "short_dte_sweet": 30,
        "short_delta_min": 0.20, "short_delta_max": 0.35, "short_delta_sweet": (0.25, 0.30),
        "long_dte_min": 150, "long_dte_max": 730, "long_dte_sweet": 365,
        "long_delta_min": 0.70, "long_delta_max": 0.90, "long_delta_sweet": (0.75, 0.85),
        "max_debit_pct": 1.0,
        # Header display values (actual filters live in PMCC_CONFIG in diagonal.py)
        "delta_min": 0.20,   "delta_max": 0.90,
        "delta_sweet": (0.75, 0.85),
        "dte_min": 21,       "dte_max": 730,
    },
    "PERM": {
        "option_type": "CALL",
        "label": "Pre-Earnings Run-up (PERM)",
        "is_perm": True,
        "delta_min": 0.35,   "delta_max": 0.65,
        "delta_sweet": (0.45, 0.55),
        "dte_min": 14,       "dte_max": 60,
    },
    "DIAGONAL": {
        "option_type": "CALL",
        "label": "Diagonal Spread",
        "is_diagonal": True,
        "short_dte_min": 21,  "short_dte_max": 45,  "short_dte_sweet": 30,
        "short_delta_min": 0.30, "short_delta_max": 0.55, "short_delta_sweet": (0.38, 0.45),
        "long_dte_min": 60,   "long_dte_max": 120, "long_dte_sweet": 75,
        "long_delta_min": 0.55, "long_delta_max": 0.85, "long_delta_sweet": (0.65, 0.75),
        "max_debit_pct": 1.0,
    },
    "DIAGONAL_PUT": {
        "option_type": "PUT",
        "label": "Diagonal Spread (Put)",
        "is_diagonal_put": True,
        "short_dte_min": 21,  "short_dte_max": 45,  "short_dte_sweet": 30,
        "short_delta_min": 0.30, "short_delta_max": 0.55, "short_delta_sweet": (0.38, 0.45),
        "long_dte_min": 60,   "long_dte_max": 120, "long_dte_sweet": 75,
        "long_delta_min": 0.55, "long_delta_max": 0.85, "long_delta_sweet": (0.65, 0.75),
        "max_debit_pct": 1.0,
    },
}

# ── Contract scoring (adapted from COTS ladder.py) ────────────────────────────

def fetch_ibkr_greeks(contracts: list) -> dict:  # DEPRECATED
    """
    Fetch live Greeks from IBKR for a list of contracts.
    Returns dict keyed by (expiration, strike, opt_type) -> greeks dict.
    Only called when IBKR is connected and market is open.
    """
    results = {}
    try:
        from helm.ibkr import check_connection
        from helm.cli.check_cmd import is_market_open
        import math

        if not check_connection()["connected"]:
            return results
        if not is_market_open():
            return results

        from ib_insync import IB, Option as IBOption
        ib = IB()
        ib.connect("127.0.0.1", 4002, clientId=14, readonly=True)

        try:
            ib_contracts = []
            for c in contracts:
                exp_fmt = c["expiration"].replace("-", "")
                opt = IBOption(
                    c["ticker"], exp_fmt, c["strike"],
                    c["opt_type"][0].upper(), "SMART", multiplier="100"
                )
                ib_contracts.append((c, opt))

            valid_opts = [o for _, o in ib_contracts]
            ib.qualifyContracts(*valid_opts)

            ticker_map = []
            for (c, opt) in ib_contracts:
                t = ib.reqMktData(opt, "106", False, False)
                ticker_map.append((c, opt, t))

            ib.sleep(3)

            def vld(v):
                return v is not None and not math.isnan(float(v)) and float(v) not in (-1.0, 0.0)

            for (c, opt, t) in ticker_map:
                key = (c["expiration"], c["strike"], c["opt_type"])
                greeks = {}
                if vld(t.bid):  greeks["bid"] = round(float(t.bid), 2)
                if vld(t.ask):  greeks["ask"] = round(float(t.ask), 2)
                if greeks.get("bid") and greeks.get("ask"):
                    greeks["mid"] = round((greeks["bid"] + greeks["ask"]) / 2, 2)
                if t.modelGreeks:
                    g = t.modelGreeks
                    if g.delta is not None:      greeks["delta"] = round(abs(float(g.delta)), 3)
                    if g.theta is not None:      greeks["theta"] = round(float(g.theta), 4)
                    if g.gamma is not None:      greeks["gamma"] = round(float(g.gamma), 4)
                    if g.vega is not None:       greeks["vega"]  = round(float(g.vega), 4)
                    if g.impliedVol is not None: greeks["iv"]    = round(float(g.impliedVol) * 100, 1)
                if greeks:
                    results[key] = greeks
        finally:
            ib.disconnect()
    except Exception:
        pass
    return results


def expected_move(spot, hv_annual_pct, dte):
    """One-sigma move in dollars over `dte` calendar days.

    `hv_annual_pct` is annualised realized vol in percent -- the convention
    shared with helm.hv_earnings.hv_from_closes and scan_cmd._hv30_from_closes,
    so this number is comparable to the scan's hv_90.

    Returns None on any missing input, so callers fail closed: an unknown
    expected move must never read as a cheap one.
    """
    try:
        if not spot or not hv_annual_pct or not dte or float(dte) <= 0:
            return None
        return float(spot) * (float(hv_annual_pct) / 100.0) * math.sqrt(float(dte) / 365.0)
    except Exception:
        return None


def breakeven_price(row):
    """Breakeven at expiry for a single-leg contract, or None.

    Strike +/- premium. The same price for either side of the trade -- what
    differs is who profits beyond it -- so this takes no direction argument.
    """
    try:
        k = float(row.get("strike") or 0)
        m = float(row.get("mid") or 0)
        if not k or not m:
            return None
        return k + m if row.get("opt_type") == "CALL" else k - m
    except Exception:
        return None


def annotate_longs(contracts, direction, spot, hv_annual_pct):
    """Attach breakeven / expected-move / be_ratio to each contract.

    be_ratio is the move the breakeven demands expressed in units of the
    expected move: 1.0 means the underlying must deliver a full 1-sigma move
    over the holding window just to return the debit.
    """
    for c in contracts:
        be = breakeven_price(c)
        em = expected_move(spot, hv_annual_pct, c.get("dte"))
        c["breakeven"] = round(be, 2) if be else None
        c["exp_move"] = round(em, 2) if em else None
        c["be_move"] = round(abs(be - spot), 2) if (be and spot) else None
        c["be_ratio"] = (round(abs(be - spot) / em, 3)
                         if (be and spot and em and em > 0) else None)
    return contracts


# HELM-101 s85: every buy-side decline is recorded here so the CLI can say WHICH
# gate emptied the board and by how much. Written by gate_longs, read only by
# _summarize_long_rejects. Module-level rather than threaded through the return
# value deliberately: HELM PG imports evaluate_contracts read-only and must keep
# receiving a plain list.
LAST_LONG_REJECTS = []


def _long_reject_reason(c):
    """The first gate a buy-side candidate fails, or None if it passes all.

    Returns (gate, detail, metric): `gate` is the stable grouping label,
    `detail` what this contract measured, `metric` the number to rank
    near-misses by (lower = closer to passing) or None when unmeasurable.
    Gate ORDER is load-bearing -- it decides which reason a contract reports --
    and is unchanged from s84.
    """
    sp = c.get("spread_pct")
    if sp is None:
        return ("spread unmeasurable", "no bid/ask", None)
    if sp > _long_spread_max():
        return (f"spread > {_long_spread_max():g}%", f"{sp:.1f}%", float(sp))
    if c.get("delta") is None:
        # The delta-band filter upstream only applies when delta is known,
        # so an unpriced contract would otherwise arrive here ungated.
        return ("delta unknown", "not priced", None)
    br = c.get("be_ratio")
    if br is None:
        return ("breakeven unmeasurable", "no expected move", None)
    if br > LONG_BE_MOVE_MAX:
        return (f"breakeven > {LONG_BE_MOVE_MAX:.2f}x expected move",
                f"{br:.2f}x", float(br))
    return None


def _with_spread_override_note(note, strategy, selected):
    """s133: append the --max-spread record to a booking's notes, when one was set."""
    if _LONG_SPREAD_OVERRIDE is None or strategy not in LONG_SINGLE_FAMILY:
        return note
    sp = selected.get("spread_pct")
    extra = (f"SPREAD LIMIT OVERRIDE (--max-spread): buy-side spread limit "
             f"{_LONG_SPREAD_OVERRIDE:g}% this run (default {LONG_SPREAD_PCT_MAX:g}%); "
             f"this contract's spread {sp:.1f}%" if sp is not None else
             f"SPREAD LIMIT OVERRIDE (--max-spread): buy-side spread limit "
             f"{_LONG_SPREAD_OVERRIDE:g}% this run (default {LONG_SPREAD_PCT_MAX:g}%)")
    return f"{note} -- {extra}" if note else extra


def gate_longs(contracts, strategy, reset=True, enforce=True):
    """HELM-101 s84 hard gates for the buy side.

    Fails CLOSED: a contract whose spread or breakeven cannot be measured is
    rejected, not admitted. An unmeasurable gate is not a passing one.

    s85: each decline is also recorded in LAST_LONG_REJECTS with its gate and
    measurement. Pass reset=False on the post-enrichment pass, so re-gating the
    survivors does not erase the pre-scoring declines.

    W85 (s93, Russ): enforce=False ANNOTATES instead of dropping -- every
    contract stays in the list, refused ones carry c["reject"] so a human
    surface can grey them and state the toll. The rule: gate facts for the
    unattended booker; display judgments for the human. Default stays
    enforce=True so the paper path cannot book a refused contract by
    omission -- a forgotten caller fails conservative, never loose.
    """
    if strategy not in LONG_SINGLE_FAMILY:
        return contracts
    if reset:
        LAST_LONG_REJECTS.clear()
    kept = []
    for c in contracts:
        verdict = _long_reject_reason(c)
        if verdict is None:
            c.pop("reject", None)
            kept.append(c)
            continue
        gate, detail, metric = verdict
        c["reject"] = f"{gate} ({detail})"
        LAST_LONG_REJECTS.append({
            "gate": gate, "detail": detail, "metric": metric,
            "strike": c.get("strike"), "expiration": c.get("expiration"),
            "dte": c.get("dte"),
        })
        if not enforce:
            kept.append(c)
    return kept


def _summarize_long_rejects(compact=False):
    """Report why the buy-side gates declined candidates (HELM-101/113 s85).

    compact=True is the one-line footer used when a board did render. Otherwise
    a grouped table with the closest miss per gate, so a gate missed by a hair
    reads differently from one missed by a mile -- the difference between "wait
    for vol to cool" and "this name is not a buy at any strike".
    """
    if not LAST_LONG_REJECTS:
        return
    groups = {}
    for r in LAST_LONG_REJECTS:
        groups.setdefault(r["gate"], []).append(r)
    ranked = sorted(groups.items(), key=lambda kv: -len(kv[1]))

    if compact:
        parts = [f"{len(v)} {k}" for k, v in ranked]
        console.print("[dim]Also declined "
                      f"{len(LAST_LONG_REJECTS)}: " + "  ".join(parts) + "[/dim]")
        return

    t = Table(box=box.SIMPLE_HEAD, show_header=True, padding=(0, 1))
    t.add_column("Gate", width=38)
    t.add_column("Declined", justify="right", width=9)
    t.add_column("Closest miss", width=40)
    for gate, rows in ranked:
        measured = [r for r in rows if r["metric"] is not None]
        if measured:
            best = min(measured, key=lambda r: r["metric"])
            exp = (best["expiration"] or "")[5:]
            where = f"   ${best['strike']:.1f} {exp}" if best["strike"] else ""
            miss = f"{best['detail']}{where}"
        else:
            miss = "[dim]unmeasurable[/dim]"
        t.add_row(gate, str(len(rows)), miss)
    console.print(t)
    console.print("[dim]Gates fail closed -- an unmeasurable spread, delta or "
                  "breakeven is a decline, not a pass.[/dim]")


def score_contract(row: dict, direction: str, delta_sweet: tuple,
                   be_ratio=None) -> float:
    """Rank a single-leg contract.

    The SHORT branch is unchanged from the seller-era scorer -- the live credit
    book is calibrated against it and must not move. The LONG branch (HELM-101
    s84) is separate, because a buyer pays the spread, pays theta and must
    outrun the breakeven: those are costs here, not merely withheld points.
    """
    score = 0.0
    delta   = abs(row.get("delta", 0) or 0)
    theta   = abs(row.get("theta", 0) or 0)
    premium = row.get("mid", 0) or 0
    oi      = row.get("oi", 0) or 0
    spread_pct = row.get("spread_pct") or None
    is_long = direction == "LONG"

    # Delta sweet spot
    d_lo, d_hi = delta_sweet
    if d_lo <= delta <= d_hi:
        score += 30
    elif (d_lo - 0.10) <= delta < d_lo or d_hi < delta <= (d_hi + 0.10):
        score += 15

    # OI liquidity
    if oi >= 5000:   score += 25
    elif oi >= 1000: score += 18
    elif oi >= 500:  score += 10
    elif oi >= 100:  score += 5

    if not is_long:
        # ── SHORT: seller scoring, unchanged ──────────────────────────────────
        # Spread tightness (as % of mid)
        if spread_pct is not None:
            if spread_pct <= 5:    score += 20
            elif spread_pct <= 10: score += 14
            elif spread_pct <= 15: score += 8
            elif spread_pct <= 20: score += 3
            # > 20%: no points, but not penalized here (flagged in display)

        # Theta (for short positions, higher theta = better)
        if theta > 0:
            if theta >= 0.05:   score += 15
            elif theta >= 0.02: score += 8
            elif theta >= 0.01: score += 3

        # Premium sanity (not too cheap, not too wide)
        if premium >= 0.50: score += 5

        return round(score, 1)

    # ── LONG: the buyer's cost structure ─────────────────────────────────────
    # Spread is a round-trip cost, so beyond the gate it subtracts rather than
    # merely withholding points (Muravyev & Pearson: relative spread, not OI,
    # is the binding liquidity control for a buyer).
    if spread_pct is not None:
        if spread_pct <= 2.0:   score += 20
        elif spread_pct <= 5.0: score += 12
        else:                   score -= min(30.0, (spread_pct - 5.0) * 3.0)

    # Theta as daily bleed, charged against what was paid rather than shown as
    # a raw dollar figure.
    if premium > 0 and theta > 0:
        bleed = theta / premium
        if bleed <= 0.002:   score += 10
        elif bleed <= 0.004: score += 5
        elif bleed <= 0.008: pass
        else:                score -= min(20.0, (bleed - 0.008) * 1500.0)

    # Breakeven against the expected move over the holding window.
    if be_ratio is not None:
        if be_ratio <= 0.50:   score += 25
        elif be_ratio <= 0.75: score += 16
        elif be_ratio <= 1.00: score += 6
        else:                  score -= min(30.0, (be_ratio - 1.0) * 40.0)

    return round(score, 1)


def spread_flag(spread_pct: Optional[float]) -> str:
    if spread_pct is None:
        return "[dim]--[/dim]"
    if spread_pct < 10:     # W189: 10.0% is already over the CSP line
        return f"[green]{spread_pct:.1f}%[/green]"
    elif spread_pct <= 15:
        return f"[yellow]{spread_pct:.1f}%[/yellow]"
    else:
        return f"[red]{spread_pct:.1f}%[/red]"


def delta_flag(delta: Optional[float], delta_min: float, delta_max: float,
               delta_sweet: tuple) -> str:
    if delta is None:
        return "[dim]--[/dim]"
    d_lo, d_hi = delta_sweet
    if d_lo <= delta <= d_hi:
        return f"[green]{delta:.2f}[/green]"
    elif delta_min <= delta <= delta_max:
        return f"[yellow]{delta:.2f}[/yellow]"
    else:
        return f"[red]{delta:.2f}[/red]"


# ── Position sizing ───────────────────────────────────────────────────────────

def suggest_contracts(strategy: str, strike: float, mid: float,
                      account_id: str, ticker: str = "",
                      iv: float = None, dte: float = None,
                      spot: float = None, spread_pct: float = None) -> tuple:
    """
    Suggest a contract count and say honestly why. Returns
    (contracts, binding, note); `note` is the line to show the trader.

    `mid` is the per-share price the risk is measured on: the option's own
    mid for CSP / long call / long put, and the LONG LEG's mid for the
    diagonal family (DIAGONAL, PMCC, DIAGONAL_PUT).

    W189: a REAL CSP whose `spread_pct` (bid-ask as % of mid, from
    risk_cap.spread_pct_of) is at or over 10% is declined the same way.

    W195: a REAL long call is also declined (0, override by typed count)
    while the real long-premium sleeve is at or over 5% or the name already
    holds a long call; a real call diagonal or PMCC while the sleeve is at or
    over 5% -- risk_cap.apply_w195_real_flags.

    0 is a decline, not "one contract" (HELM-110 s85):
      COVERED_CALL  -- fewer than 100 shares held
      CSP           -- one contract over the $5,000 one-sigma cap or the 5%
                       collateral ceiling (W160)
      LONG_CALL, diagonal family -- ONE contract's debit (the long leg's, for
                       a diagonal) already over $5,000 (W201)
    Everything else still floors to 1 -- LONG_PUT (W201 did not decide it),
    spreads, condors, straddles -- and the note says "floored", never
    "sized by the cap". All wording comes from risk_cap.size_decision, so the
    CLI, the board and the paper book cannot describe the same trade two ways.

    `iv` (percent, e.g. 30.0) and `dte` are needed for the CSP one-sigma cap;
    without them CSP falls back to the collateral limit alone and says so.
    """
    from helm import risk_cap
    conn = None
    try:
        conn = get_conn()
        settings = conn.execute(
            "SELECT * FROM strategy_settings WHERE account_id = ? AND strategy = ?",
            (account_id, strategy)
        ).fetchone()
        account = conn.execute(
            "SELECT * FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()

        if not settings or not account:
            return 1, None, None

        risk_pct = settings["risk_pct_per_trade"] or 0.05
        portfolio_value = account["portfolio_value"] or account["buying_power"] or 0

        if portfolio_value <= 0:
            return 1, None, None

        # Covered call: shares owned // 100 is a PHYSICAL cap, not a preference
        # -- you cannot cover a call you have no shares for. HELM-110 s85: this
        # returns 0 rather than 1 when the holding is short of a round lot, so a
        # naked call is declined instead of quietly suggested. No ticker means
        # the holding is unknowable here, which is also a decline.
        if strategy == "COVERED_CALL":
            if not ticker:
                return 0, "covered_shares", None
            sp = conn.execute(
                "SELECT shares FROM stock_positions WHERE ticker=? AND account_id=?",
                (ticker.upper(), account_id)
            ).fetchone()
            shares = int(sp["shares"] or 0) if sp else 0
            return shares // 100, "covered_shares", None

        if strategy in risk_cap.DIAGONAL_FAMILY:
            # s134 (Russ, 2026-10-24): no $5,000 cap and no long-premium sleeve.
            # A diagonal / PMCC is sized against the book limits -- the HELM
            # sleeve, 20% per name, 30% per sector -- on the LONG leg's cost
            # (helm/sleeve.py). 0 is a decline; a typed count overrides.
            if not mid or mid <= 0:
                return 1, None, None
            from helm import sleeve
            n, b, note = sleeve.size(strategy, ticker, mid * 100, account_id)
            if n is None:
                return 1, None, "the sleeve limits could not run (no ticker)"
            return n, b, note

        if strategy in LONG_SINGLE_FAMILY or strategy in risk_cap.DIAGONAL_FAMILY:
            # (s134: only LONG_CALL / LONG_PUT reach here now -- retired
            # structures, sized as before until they are parked.)
            # W160: a long's risk is its FULL debit (a diagonal's: the long
            # leg's) against $5,000. The cash ceiling sits behind it: for a
            # long call/put the HELM-101 stop-adjusted budget (debit x
            # LONG_STOP_FRACTION against risk_pct of portfolio), for a
            # diagonal the debit against the same budget. Two units, two
            # separate counts, never one fed into the other (s123 fix).
            if not mid or mid <= 0:
                return 1, None, None
            debit_1 = mid * 100
            by_cap = int(RISK_CAP_PER_TRADE / debit_1)
            per_budget = (debit_1 * LONG_STOP_FRACTION
                          if strategy in LONG_SINGLE_FAMILY else debit_1)
            by_cash = int((portfolio_value * risk_pct) / per_budget)
            raw, binding = ((by_cap, "risk_cap") if by_cap <= by_cash
                            else (by_cash, "cash_ceiling"))
            if raw > 20:
                raw, binding = 20, "ceiling"
            # W195 (Russ, 2026-09-27): on the REAL book a long call is not
            # suggested while the real long-premium sleeve is at or over 5%,
            # or while the name already holds a long call; a call diagonal or
            # PMCC not while the sleeve is at or over 5%. A flag, not a
            # block: it declines like W201 (0), and a typed count overrides.
            # Every caller of this function sizes a REAL trade -- the paper
            # book sizes in helm/cli/_paper_open.py and never comes here.
            return risk_cap.apply_w195_real_flags(
                strategy, ticker, account_id,
                risk_cap.size_decision(strategy, raw, binding, debit_1))

        if strategy == "CSP":
            # s134 (Russ, 2026-10-24): the $5,000 one-sigma cap and the 5% cash
            # ceiling are gone. A CSP is sized against the book limits on its
            # collateral (strike x 100): the HELM sleeve, 20% per name, 30% per
            # sector (helm/sleeve.py). The W189 spread flag still applies.
            from helm import sleeve
            collateral_1 = (strike * 100) if strike else None
            n, b, note = sleeve.size("CSP", ticker, collateral_1, account_id)
            if n is None:
                return 1, None, "the sleeve limits could not run (no ticker or strike)"
            return risk_cap.apply_w189_flag(strategy, spread_pct, (n, b, note))

        # Anything else (IRON_CONDOR / spreads / straddles passed here with a
        # strike as a collateral proxy): the pre-W160 cash rule, floored to 1
        # as before -- and labelled as floored when it was.
        collateral_1 = (strike * 100) if strike else None
        raw = int((portfolio_value * risk_pct) / collateral_1) if collateral_1 else 0
        binding = "cash_ceiling"
        if raw > 20:
            raw, binding = 20, "ceiling"
        return risk_cap.size_decision(strategy, raw, binding, collateral_1 or 0)
    except Exception:
        return 1, None, None
    finally:
        # HELM-110 s85: the connection outlives every early return above, so it
        # is closed here rather than mid-function. Closing it early is what made
        # the COVERED_CALL branch raise into the bare except and size to 1.
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


# ── Main fetch and evaluation ─────────────────────────────────────────────────


class ChainReadError(Exception):
    """s149: raised by fetch_chain_from_ibkr(report_errors=True) when IB Gateway could not be
    reached, or the read failed -- so a proposal tool can say so instead of "no quotes"."""


def fetch_chain_from_ibkr(ticker, opt_type, target_exps, spot, atr,
                           delta_min, delta_max, delta_sweet,
                           spread_threshold=0.25, pin=None, strike_range=None, report_errors=False, borrow=False):
    # Fetch live/frozen options chain from IBKR.
    # s147: strike_range=(lo, hi), when given, replaces the spot +/- 3xATR strike
    # window (helm pmcc reads deep in-the-money LEAPS strikes for the long). None
    # (every other caller) leaves the window exactly as it was.
    # Live when market open; frozen (2) when closed (type 1 returns -1 quotes outside RTH).
    # Returns list of contract dicts. Empty list = fallback to yfinance.
    import math
    from ib_insync import IB, Option as IBOption

    results = []
    ib = IB()
    _connected = False      # s149: report_errors tells a refused connection from a failed read
    try:
        ib.connect("127.0.0.1", 4002, clientId=15, readonly=True, timeout=15)
        _connected = True
        ib.RequestTimeout = 45  # HELM-009: hung IBKR request raises/returns bounded instead of stalling the batch (caught upstream as a skip)
        from helm.cli.check_cmd import is_market_open
        ib.reqMarketDataType(2)  # HELM-076: frozen; IBKR upgrades to live when a live session exists
        import atexit; atexit.register(lambda: ib.disconnect() if ib.isConnected() else None)

        # s174: borrow=True (the put and spread lists) also asks for the stock's shares available to borrow
        # (generic tick 236 -> shortableShares); it is read during the option waits below. Off for every other caller.
        _borrow_t = None
        if borrow:
            try:
                from ib_insync import Stock as _BStock
                _bs = _BStock(ticker, "SMART", "USD")
                ib.qualifyContracts(_bs)
                if getattr(_bs, "conId", 0):
                    _borrow_t = ib.reqMktData(_bs, "236", False, False)
            except Exception:
                _borrow_t = None

        for exp, days in target_exps:
            exp_fmt = exp.replace("-", "")

            # Qualify stock to get conId (required for reqSecDefOptParams)
            from ib_insync import Stock as IBStock
            stk = IBStock(ticker, "SMART", "USD")
            try:
                ib.qualifyContracts(stk)
            except Exception:
                pass
            con_id = getattr(stk, "conId", 0) or 0

            # Discover strikes via reqSecDefOptParams
            params = ib.reqSecDefOptParams(ticker, "", "STK", con_id)
            ib.sleep(1)

            all_strikes = set()
            for p in params:
                if exp_fmt in p.expirations:
                    all_strikes.update(p.strikes)
            if not all_strikes:
                continue

            # Filter to spot +/- 3xATR (s177: one helper, shared with the batched reader)
            filtered = _strike_window(all_strikes, spot, atr, strike_range)
            if not filtered:
                continue
            # s130 (2026-10-14): a PINNED strike is always fetched, inside the
            # window or not. W97 made a pin an identity, not a candidate, but
            # the 3xATR window still decided what was pulled, so a put sold
            # further out than 3 ATR could not be recorded (CSCO $105, spot
            # $114.75, window $106.83-$122.67). Only the pinned expiry; only a
            # strike the exchange lists (all_strikes), so a typo still refuses.
            _pin_k = None
            if pin is not None and exp == pin[1]:
                _pin_k = next((s for s in all_strikes if abs(s - pin[0]) < 1e-6), None)
                if _pin_k is not None and _pin_k not in filtered:
                    filtered = sorted(set(filtered) | {_pin_k})

            opt_right = "P" if opt_type == "PUT" else "C"
            raw_opts = [(s, IBOption(ticker, exp_fmt, s, opt_right, "SMART", "", "USD"))
                        for s in filtered]

            try:
                ib.qualifyContracts(*[o for _, o in raw_opts])
            except Exception:
                pass

            tmap = []
            for (strike, opt) in raw_opts:
                if not getattr(opt, "conId", 0):
                    continue
                t = ib.reqMktData(opt, "106,101", False, False)
                tmap.append((strike, opt, t))

            ib.sleep(3)

            results.extend(_quote_rows(tmap, ticker, exp, days, spot, opt_type, delta_min, delta_max,
                                       spread_threshold, _pin_k))

        if borrow:                                   # s174: the same figure on every row of this name
            _sh = _shortable(_borrow_t)
            for _r in results:
                _r["shortable_shares"] = _sh
        # s149: a connection that dropped mid-read returns empty tickers, not an error
        if report_errors and not ib.isConnected():
            raise ChainReadError("IB Gateway connection lost while reading")
    except ChainReadError:
        raise
    except Exception as _e:
        # s149: report_errors=True (the proposal tools) -- say what failed. Without it (every
        # older caller) an error still reads as an empty chain, exactly as before.
        if report_errors:
            if not _connected:
                raise ChainReadError("IB Gateway not reachable on client 15 (%s%s)"
                                     % (type(_e).__name__, (": %s" % _e) if str(_e) else ""))
            raise ChainReadError("chain read failed after connecting (%s: %s)" % (type(_e).__name__, _e))
    finally:
        try: ib.disconnect()
        except Exception: pass

    return results



# -- s177: pieces of fetch_chain_from_ibkr, pulled out unchanged so the batched reader below uses the same
#    strike window and the same quote rules (one copy of each, never two).

def _strike_window(all_strikes, spot, atr, strike_range):
    """The strikes read for one expiry: strike_range when given, else spot +/- 3 x ATR (nearest 20 if none).
    An empty list means: skip this expiry."""
    if strike_range is not None:
        return sorted(s for s in all_strikes if strike_range[0] <= s <= strike_range[1])
    atr_buf = atr * 3
    filtered = sorted(s for s in all_strikes if (spot - atr_buf) <= s <= (spot + atr_buf))
    if not filtered:
        filtered = sorted(all_strikes, key=lambda s: abs(s - spot))[:20]
    return filtered


def _vld(v):
    import math
    try:
        f = float(v)
        return not math.isnan(f) and f not in (-1.0, 0.0)
    except Exception:
        return False


def _shortable(borrow_ticker):
    """s174: IB's shares available to borrow (generic tick 236), or None when not read."""
    import math
    try:
        v = getattr(borrow_ticker, "shortableShares", None) if borrow_ticker is not None else None
        f = float(v)
        if not math.isnan(f) and f >= 0:
            return int(f)
    except Exception:
        pass
    return None


def _quote_rows(tmap, ticker, exp, days, spot, opt_type, delta_min, delta_max, spread_threshold, _pin_k):
    """One expiry's quotes -> contract rows, under the reader's rules (two-sided market, spread threshold,
    delta band; a pinned strike passes the selection rules). tmap: [(strike, option, ticker_data)]."""
    import math
    vld = _vld
    results = []
    for (strike, opt, t) in tmap:
        bid = float(t.bid) if vld(t.bid) else None
        ask = float(t.ask) if vld(t.ask) else None
        if not bid or not ask or bid <= 0 or ask <= 0:
            continue
        mid = round((bid + ask) / 2, 2)
        spread_pct = round((ask - bid) / mid * 100, 1) if mid > 0 else 99
        _is_pin = _pin_k is not None and abs(strike - _pin_k) < 1e-6
        if spread_pct > spread_threshold * 100 and not _is_pin:
            continue

        delta = theta = iv = gamma = vega = None
        for gattr in ("modelGreeks", "lastGreeks"):
            g = getattr(t, gattr, None)
            if g:
                if vld(getattr(g, "delta", None)):
                    delta = abs(float(g.delta))
                if vld(getattr(g, "theta", None)):
                    theta = abs(float(g.theta))
                # s138: keep gamma and vega -- entry_snapshot.py already
                # stores contract["gamma"]/["vega"], but this reader dropped
                # them (2 of 73 closed real CSPs had gamma, none vega).
                if vld(getattr(g, "gamma", None)):
                    gamma = abs(float(g.gamma))
                if vld(getattr(g, "vega", None)):
                    vega = abs(float(g.vega))
                if vld(getattr(g, "impliedVol", None)):
                    iv = round(float(g.impliedVol) * 100, 1)
                break

        if delta is None and iv is not None:
            try:
                from scipy.stats import norm as _n
                iv_d = iv / 100.0
                T = days / 365.0
                d1 = (math.log(spot / strike) + (0.045 + 0.5 * iv_d**2) * T) / (iv_d * math.sqrt(T))
                delta = abs(_n.cdf(d1) - 1) if opt_type == "PUT" else _n.cdf(d1)
            except Exception:
                pass

        # HELM-140 (W87): an unmeasurable delta cannot prove itself
        # inside the band -- fail CLOSED, as the buy-side gate and the
        # condor/spread evaluators already do. The MA 585P ITM artifact
        # (2026-07-29, SELL_GATED) came through this exact line: no
        # delta, no IV for the fallback, richest premium wins.
        # s130: the pinned contract is recorded as filled, so the delta
        # band (a selection rule) does not apply to it; it still needs a
        # two-sided market (above).
        if (delta is None or not (delta_min <= delta <= delta_max)) and not _is_pin:
            continue

        oi, oi_read = 0, False
        try:
            # s174: ib_insync fills an option's open interest (generic tick 101) into
            # putOpenInterest / callOpenInterest, never openInterest -- so this read 0 always.
            for _oa in (("putOpenInterest" if opt_type == "PUT" else "callOpenInterest"), "openInterest"):
                v = getattr(t, _oa, None)
                if vld(v):
                    oi, oi_read = int(float(v)), True
                    break
        except Exception:
            pass

        results.append({
            "ticker": ticker, "expiration": exp, "dte": days,
            "strike": strike, "opt_type": opt_type, "direction": "SHORT",
            "bid": round(bid, 2), "ask": round(ask, 2), "mid": mid,
            "spread": round(ask - bid, 2), "spread_pct": spread_pct,
            "delta": round(delta, 3) if delta else None,
            "theta": round(theta, 3) if theta else None,
            "gamma": round(gamma, 5) if gamma else None,
            "vega": round(vega, 4) if vega else None,
            "iv": iv, "oi": oi, "oi_read": oi_read, "volume": 0,
            "source": "ibkr",
        })
    return results


def fetch_chains_batched(reqs, line_cap=40, client_id=15):
    """s177: the same reading as fetch_chain_from_ibkr(report_errors=True) for many names on ONE connection,
    with their quotes read in waves that share the waits. A wave holds whole names up to `line_cap` quote
    lines (a name bigger than the cap goes alone); each wave's lines are cancelled before the next, so the
    run never holds more than one wave of lines -- the rest of the account's 100 stays free.
    reqs: [{ticker, opt_type, target_exps, spot, atr, delta_min, delta_max, spread_threshold,
            strike_range, borrow}]. Returns {ticker: (rows, error or None)}; the error texts are the
    ChainReadError texts fetch_chain_from_ibkr gives."""
    from ib_insync import IB, Option as IBOption, Stock as IBStock
    out = {}
    ib = IB()
    try:
        ib.connect("127.0.0.1", 4002, clientId=client_id, readonly=True, timeout=15)
    except Exception as _e:
        msg = ("IB Gateway not reachable on client %d (%s%s)"
               % (client_id, type(_e).__name__, (": %s" % _e) if str(_e) else ""))
        return {r["ticker"]: ([], msg) for r in reqs}
    lost = "IB Gateway connection lost while reading"
    try:
        ib.RequestTimeout = 45
        ib.reqMarketDataType(2)  # HELM-076: frozen; IBKR upgrades to live when a live session exists
        # 1. strikes for every name (no quote lines used)
        plans = []
        for r in reqs:
            t = r["ticker"]
            if not ib.isConnected():
                out[t] = ([], lost)
                continue
            try:
                stk = IBStock(t, "SMART", "USD")
                try:
                    ib.qualifyContracts(stk)
                except Exception:
                    pass
                params = ib.reqSecDefOptParams(t, "", "STK", getattr(stk, "conId", 0) or 0)
                right = "P" if r["opt_type"] == "PUT" else "C"
                exps = []
                for exp, days in r["target_exps"]:
                    exp_fmt = exp.replace("-", "")
                    all_strikes = set()
                    for p in params:
                        if exp_fmt in p.expirations:
                            all_strikes.update(p.strikes)
                    if not all_strikes:
                        continue
                    filtered = _strike_window(all_strikes, r["spot"], r["atr"], r.get("strike_range"))
                    if not filtered:
                        continue
                    exps.append((exp, days, [(s, IBOption(t, exp_fmt, s, right, "SMART", "", "USD"))
                                             for s in filtered]))
                plans.append((r, stk, exps))
            except Exception as _e:
                out[t] = ([], "chain read failed after connecting (%s: %s)" % (type(_e).__name__, _e))
        ib.sleep(1)
        # 2. the waves
        waves, cur, n = [], [], 0
        for pl in plans:
            k = sum(len(o) for _, _, o in pl[2]) + (1 if pl[0].get("borrow") else 0)
            if cur and n + k > line_cap:
                waves.append(cur)
                cur, n = [], 0
            cur.append(pl)
            n += k
        if cur:
            waves.append(cur)
        for wave in waves:
            if not ib.isConnected():
                for pl in wave:
                    out[pl[0]["ticker"]] = ([], lost)
                continue
            held = []
            try:
                btick = {}
                for r, stk, _ in wave:                 # borrow first: it gets the whole wave's wait
                    if r.get("borrow") and getattr(stk, "conId", 0):
                        btick[r["ticker"]] = ib.reqMktData(stk, "236", False, False)
                        held.append(stk)
                opts = [o for _, _, exps in wave for _, _, so in exps for _, o in so]
                try:
                    if opts:
                        ib.qualifyContracts(*opts)
                except Exception:
                    pass
                tmaps = []
                for r, stk, exps in wave:
                    per = []
                    for exp, days, so in exps:
                        tm = []
                        for strike, opt in so:
                            if not getattr(opt, "conId", 0):
                                continue
                            tm.append((strike, opt, ib.reqMktData(opt, "106,101", False, False)))
                            held.append(opt)
                        per.append((exp, days, tm))
                    tmaps.append((r, per))
                ib.sleep(3)
                for _ in range(2):                     # a borrow figure not in yet: up to 2 more seconds
                    if all(_shortable(bt) is not None for bt in btick.values()):
                        break
                    ib.sleep(1)
                ok = ib.isConnected()
                for r, per in tmaps:
                    t = r["ticker"]
                    if not ok:
                        out[t] = ([], lost)
                        continue
                    try:
                        rows = []
                        for exp, days, tm in per:
                            rows.extend(_quote_rows(tm, t, exp, days, r["spot"], r["opt_type"], r["delta_min"],
                                                    r["delta_max"], r["spread_threshold"], None))
                        if r.get("borrow"):
                            sh = _shortable(btick.get(t))
                            for x in rows:
                                x["shortable_shares"] = sh
                        out[t] = (rows, None)
                    except Exception as _e:
                        out[t] = ([], "chain read failed after connecting (%s: %s)" % (type(_e).__name__, _e))
            except Exception as _e:
                for pl in wave:
                    out.setdefault(pl[0]["ticker"],
                                   ([], "chain read failed after connecting (%s: %s)" % (type(_e).__name__, _e)))
            finally:
                for c in held:
                    try:
                        ib.cancelMktData(c)
                    except Exception:
                        pass
    finally:
        try:
            ib.disconnect()
        except Exception:
            pass
    for r in reqs:                                     # nothing silently missing
        out.setdefault(r["ticker"], ([], "chain read failed after connecting (not read)"))
    return out


# ── HELM-106 (s82): entry-runway invariant ────────────────────────────────────
# A position must not be opened inside, or within touching distance of, its own
# management window. In June 2026 iron condors and CSPs were booked at 21-25 DTE
# against a 21-DTE management rule: the next daily check fired DTE_MANAGE and
# closed them after a mean of 3 days, each close paying a round-trip spread.
# 42 closed condors, 10% win rate, -$6,107 — while the same structure entered to
# spec won 73%. See claude/HELM-condor-loss-root-cause.md.
#
# The fault was two hand-maintained numbers drifting apart: STRATEGY_CONFIG's
# dte_min (what the open path enforces) and strategy_settings.dte_exit_threshold
# (what the exit path acts on). Rather than patch one strategy, derive the floor
# so the two cannot disagree again.
DTE_RUNWAY_MARGIN = 7          # minimum days of runway past the management line
_DTE_EXIT_CACHE = {}


def _manage_threshold(strategy):
    """The DTE at which this strategy starts being managed, from settings."""
    if strategy in _DTE_EXIT_CACHE:
        return _DTE_EXIT_CACHE[strategy]
    thr = None
    try:
        from helm.db import get_conn
        conn = get_conn()
        try:
            row = conn.execute(
                "SELECT dte_exit_threshold FROM strategy_settings "
                "WHERE strategy = ? AND dte_exit_threshold IS NOT NULL "
                "ORDER BY is_default DESC LIMIT 1", (strategy,)).fetchone()
            thr = row[0] if row else None
        finally:
            conn.close()
    except Exception:
        thr = None
    _DTE_EXIT_CACHE[strategy] = thr
    return thr


def _entry_dte_floor(strategy, dte_min):
    """Raise dte_min so an entry always clears its management line by a margin.

    Returns dte_min unchanged when the threshold cannot be read -- a guard that
    cannot look up its own rule should not silently invent one.
    """
    thr = _manage_threshold(strategy)
    if thr is None:
        return dte_min
    floor = int(thr) + DTE_RUNWAY_MARGIN
    if dte_min is None:
        return floor
    return max(int(dte_min), floor)


def evaluate_contracts(ticker: str, strategy: str, config: dict,
                       dte_target: Optional[int] = None,
                       top_n: int = 8,
                       enforce_long_gates: bool = True,
                       pin=None) -> list:
    """
    Fetch options chain and score contracts for the given strategy.
    Returns list of scored contract dicts, sorted by score desc.
    """
    import yfinance as yf
    import numpy as np

    opt_type  = config["option_type"]
    direction = config["direction"]
    # HELM-135 (W71): sell-side entry bands are the INTERSECTION of this
    # config and strategy_settings -- the tighter of each edge wins, so the
    # displayed preference and the enforced band can no longer disagree.
    # Buy-side strategies are untouched. Narrowing only: this can never
    # admit a contract the previous code refused. Fails open if settings
    # are unreadable, like _entry_dte_floor below.
    from helm.entry_bands import effective_bands as _eff_bands
    _bands, _band_notes = _eff_bands(strategy, config)
    delta_min = _bands["delta_min"]
    delta_max = _bands["delta_max"]
    delta_sweet = config["delta_sweet"]
    dte_min   = _bands["dte_min"]
    dte_max   = _bands["dte_max"]

    if dte_target:
        dte_min = max(7, dte_target - 7)
        dte_max = dte_target + 7
    # HELM-106: a targeted DTE may not undercut the management line either
    dte_min = _entry_dte_floor(strategy, dte_min)

    tk = yf.Ticker(ticker)
    info = tk.fast_info
    spot = getattr(info, "last_price", None)
    if not spot:
        hist = tk.history(period="5d")
        spot = float(hist["Close"].iloc[-1]) if not hist.empty else None
    if not spot:
        raise ValueError(f"Cannot fetch price for {ticker}")

    # Quick ATR(14) for strike range filtering
    atr = spot * 0.05  # default: 5% of spot
    try:
        _hist = tk.history(period="30d", interval="1d")
        if not _hist.empty and len(_hist) >= 14:
            _tr = (_hist["High"] - _hist["Low"]).rolling(14).mean()
            _atr = _tr.iloc[-1]
            if _atr and not (_atr != _atr):  # not NaN
                atr = round(float(_atr), 2)
    except Exception:
        pass

    # HELM-101 s84: realized vol for the expected-move test. Same convention as
    # helm.hv_earnings so this is comparable to the scan's hv_90. Left as None
    # on any failure -- gate_longs() fails closed on a missing be_ratio.
    # Long family only: the sell side has no use for it, and paper generation
    # books in a loop -- an extra 1y history per name would be pure throttling
    # risk for no benefit.
    hv_annual = None
    if strategy in LONG_SINGLE_FAMILY:
        try:
            from helm.hv_earnings import hv_from_closes
            _h1y = tk.history(period="1y", interval="1d")
            if not _h1y.empty:
                hv_annual = (hv_from_closes(_h1y["Close"], 90)
                             or hv_from_closes(_h1y["Close"], 30))
        except Exception:
            hv_annual = None

    today = date.today()
    expirations = tk.options
    target_exps = []
    for exp in expirations:
        d = (datetime.strptime(exp, "%Y-%m-%d").date() - today).days
        if dte_min <= d <= dte_max:
            target_exps.append((exp, d))

    # s133 (2026-10-23): a PINNED expiry is always fetched, inside the entry DTE
    # window or not. The window is a rule for CHOOSING a trade; a pin records
    # one already made. JPM $335P 2026-11-20 sold 10-22 sat at 28 DTE against a
    # 30-DTE floor and could not be booked. Only an expiry the exchange lists,
    # so a mistyped date still refuses.
    if pin is not None:
        _pin_exp = str(pin[1])[:10]
        if _pin_exp in tuple(expirations) and all(e != _pin_exp for e, _ in target_exps):
            target_exps.append(
                (_pin_exp, (datetime.strptime(_pin_exp, "%Y-%m-%d").date() - today).days))

    if not target_exps:
        raise ValueError(f"No expiries found in {dte_min}-{dte_max} DTE range")

    # ── Try IBKR primary chain ────────────────────────────────────────────────
    contracts = fetch_chain_from_ibkr(
        ticker, opt_type, target_exps, spot, atr or (spot * 0.05),
        delta_min, delta_max, delta_sweet,
        spread_threshold=config.get("spread_threshold", 0.25),
        pin=pin,
    )
    _ibkr_source = len(contracts) > 0
    if not _ibkr_source:
        # ── yfinance fallback ─────────────────────────────────────────────────
        console.print("  [yellow]⚠  IBKR chain unavailable — using yfinance data (may be stale)[/yellow]")
        console.print()
    if _ibkr_source:
        # Enrich OI from yfinance (IBKR OI unreliable in snapshot)
        try:
            _oi_map = {}
            for exp, _ in target_exps:
                try:
                    _chain = tk.option_chain(exp)
                    _df = _chain.puts if opt_type == "PUT" else _chain.calls
                    for _, _row in _df.iterrows():
                        _k = (exp, float(_row["strike"]))
                        _oi_map[_k] = oi_int(_row.get("openInterest"))
                except Exception:
                    pass
            for c in contracts:
                _k = (c["expiration"], c["strike"])
                if _k in _oi_map and _oi_map[_k] > 0:
                    c["oi"] = _oi_map[_k]
        except Exception:
            pass

        # Score IBKR contracts. HELM-101 s84: the buy side is annotated with
        # breakeven/expected-move and gated before scoring.
        annotate_longs(contracts, direction, spot, hv_annual)
        contracts = gate_longs(contracts, strategy,
                               enforce=enforce_long_gates)
        for c in contracts:
            c["score"] = score_contract(c, direction, delta_sweet,
                                        be_ratio=c.get("be_ratio"))
        contracts.sort(key=lambda x: -x["score"])
        return contracts[:top_n]

    # yfinance fallback path
    contracts = []
    for exp, days in target_exps:
        try:
            chain = tk.option_chain(exp)
            df = chain.puts if opt_type == "PUT" else chain.calls

            for _, row in df.iterrows():
                strike = float(row["strike"])
                bid = row.get("bid", None)
                ask = row.get("ask", None)
                oi = oi_int(row.get("openInterest"))
                vol = oi_int(row.get("volume"))
                iv = row.get("impliedVolatility", None)

                if bid is None or ask is None or bid <= 0 or ask <= 0:
                    continue
                if oi < 500:
                    continue

                mid = (float(bid) + float(ask)) / 2
                spread = float(ask) - float(bid)
                spread_pct = (spread / mid * 100) if mid > 0 else None

                # Estimate delta using Black-Scholes if no Greeks available
                delta = row.get("delta", None)
                theta = row.get("theta", None)

                if delta is None and iv is not None and float(iv) > 0:
                    try:
                        iv_val = float(iv)
                        T = days / 365.0
                        S, K, r = spot, strike, 0.045
                        d1 = (math.log(S/K) + (r + 0.5*iv_val**2)*T) / (iv_val*math.sqrt(T))
                        from scipy.stats import norm
                        if opt_type == "PUT":
                            delta = norm.cdf(d1) - 1
                        else:
                            delta = norm.cdf(d1)
                    except Exception:
                        pass

                if delta is not None:
                    delta = abs(float(delta))

                # Filter by delta range -- HELM-140 (W87): delta unknown is
                # a refusal, not a pass (fail closed; see the ibkr branch).
                if delta is None or not (delta_min <= delta <= delta_max):
                    continue

                contract = {
                    "ticker": ticker,
                    "expiration": exp,
                    "dte": days,
                    "strike": strike,
                    "opt_type": opt_type,
                    "direction": direction,
                    "bid": round(float(bid), 2),
                    "ask": round(float(ask), 2),
                    "mid": round(mid, 2),
                    "spread": round(spread, 2),
                    "spread_pct": round(spread_pct, 1) if spread_pct else None,
                    "oi": oi,
                    "volume": vol,
                    "delta": round(delta, 3) if delta else None,
                    "theta": round(float(theta), 3) if theta else None,
                    "iv": round(float(iv) * 100, 1) if iv else None,
                    "premium_total": round(mid * 100, 2),
                }

                contract["score"] = score_contract(contract, direction, delta_sweet)
                contracts.append(contract)

        except Exception:
            continue

    # HELM-101 s84: annotate + gate the buy side before spending enrichment
    # slots on contracts that cannot survive the breakeven test.
    annotate_longs(contracts, direction, spot, hv_annual)
    contracts = gate_longs(contracts, strategy,
                           enforce=enforce_long_gates)
    for c in contracts:
        c["score"] = score_contract(c, direction, delta_sweet,
                                    be_ratio=c.get("be_ratio"))

    # Enrich top contracts with live IBKR Greeks
    contracts.sort(key=lambda c: -c["score"])
    top_contracts = contracts[:top_n]
    
    ibkr_data = fetch_ibkr_greeks(top_contracts)
    for c in top_contracts:
        key = (c["expiration"], c["strike"], c["opt_type"])
        if key in ibkr_data:
            g = ibkr_data[key]
            # Update with live IBKR data (more accurate than yfinance)
            if "bid" in g:    c["bid"]   = g["bid"]
            if "ask" in g:    c["ask"]   = g["ask"]
            if "mid" in g:    c["mid"]   = g["mid"]
            if "delta" in g:  c["delta"] = g["delta"]
            if "theta" in g:  c["theta"] = g["theta"]
            if "gamma" in g:  c["gamma"] = g["gamma"]
            if "iv" in g:     c["iv"]    = g["iv"]
            # Recalculate spread with live bid/ask
            if "bid" in g and "ask" in g and g["mid"] > 0:
                c["spread"] = round(g["ask"] - g["bid"], 2)
                c["spread_pct"] = round((c["spread"] / g["mid"]) * 100, 1)
            # Recalculate premium total with live mid
            if "mid" in g:
                c["premium_total"] = round(g["mid"] * 100, 2)
            # Rescore with live data
            # HELM-101 s84 FIX: rescore against THIS strategy's band.
            # The previous line resolved to CSP's (0.25, 0.35) for every
            # strategy -- contract dicts carry no "strategy" key -- which
            # inverted the delta term for a 0.70-0.80 long call.
            annotate_longs([c], c["direction"], spot, hv_annual)
            c["score"] = score_contract(c, c["direction"], delta_sweet,
                                        be_ratio=c.get("be_ratio"))
            c["source"] = "ibkr-live"
        else:
            c["source"] = "yfinance"
    
    # Re-gate after enrichment: a live spread can breach a gate the yfinance
    # quote passed. reset=False so the pre-scoring declines survive (s85).
    top_contracts = gate_longs(top_contracts, strategy, reset=False,
                               enforce=enforce_long_gates)

    # Re-sort after IBKR enrichment
    top_contracts.sort(key=lambda c: -c["score"])
    return top_contracts


# ── Command ───────────────────────────────────────────────────────────────────


def _pin_pick(items, pin_strike, pin_expiry, strike_key="strike",
              long_key=None, pin_long=None):
    """Find the ONE item matching an explicitly named strike and expiry.

    W7 (s86): `--confirm` re-pulls the chain AFTER the trader has chosen, so a
    rank chosen against the displayed board can point at a different contract
    in the fresh pull -- different strike, different expiry, same rank. Naming
    the contract removes that, because a rank is a property of a list and the
    list gets rebuilt.

    Returns (item, None) on exactly one match, else (None, reason). Never picks
    a "closest" contract: booking something adjacent to what was asked for is
    precisely the failure this exists to prevent, so zero matches and several
    matches are both refusals.
    """
    want_exp = str(pin_expiry)[:10]
    try:
        want_strike = float(pin_strike)
    except (TypeError, ValueError):
        return None, f"unreadable strike {pin_strike!r}"
    want_long = None
    if pin_long is not None:
        try:
            want_long = float(pin_long)
        except (TypeError, ValueError):
            return None, f"unreadable long strike {pin_long!r}"

    hits = []
    for it in items:
        try:
            s = float(it.get(strike_key))
        except (TypeError, ValueError):
            continue
        if abs(s - want_strike) > 0.005:
            continue
        if str(it.get("expiration") or "")[:10] != want_exp:
            continue
        if want_long is not None and long_key:
            try:
                lk = float(it.get(long_key))
            except (TypeError, ValueError):
                continue
            if abs(lk - want_long) > 0.005:
                continue
        hits.append(it)

    if len(hits) == 1:
        return hits[0], None
    if not hits:
        return None, (f"no contract at ${want_strike:g} expiring {want_exp} in the "
                      f"chain just pulled -- it may have moved or gone illiquid")
    return None, (f"{len(hits)} contracts match ${want_strike:g} {want_exp} -- "
                  f"pass --long-strike to say which")


def _pin_refusal(kind, err, items, strike_key="strike"):
    """Explain a refused pin, and show what the fresh pull actually holds."""
    console.print()
    console.print(f"[red]Not opened — {err}[/red]")
    console.print(f"[dim]The chain is re-pulled at confirm time, so the {kind} you "
                  f"picked is verified rather than assumed. Nothing was booked.[/dim]")
    if items:
        console.print("[dim]Available now:[/dim]")
        for it in items[:8]:
            try:
                console.print(f"  [dim]${float(it.get(strike_key)):g}  "
                              f"{str(it.get('expiration') or '')[:10]}[/dim]")
            except (TypeError, ValueError):
                continue
    console.print()


# ---- HELM-152 (W84): the receipt check ---------------------------------------
# What the CALLER said it wanted, from --expect-contracts / --expect-fill. A
# module global rather than a threaded parameter on purpose: `helm open` is a
# single-shot process (PG spawns one per logged fill), there is no second
# booking in flight, and threading two more arguments through three confirm
# flows and their call sites is more places to get wrong than this is.
# Unset => no check, which is the interactive case: the person reading the
# prompts is the receipt.
_EXPECT = {"contracts": None, "fill": None}


def _expectation_holds(num_contracts, fill) -> bool:
    """False -> print the refusal and book nothing. Called before the final
    confirmation in every flow that writes a position, so a mismatch never
    reaches the database: a MISSING position is visible to the trader, a
    wrong one is not."""
    from helm.fill_guard import compare, refusal_text
    reason = compare(_EXPECT.get("contracts"), _EXPECT.get("fill"),
                     num_contracts, fill)
    if reason is None:
        return True
    console.print()
    console.print("[red]%s[/red]" % refusal_text(reason))
    console.print()
    return False


# s126 (Russ, 2026-10-03): credit verticals and iron condors are booked LEG BY
# LEG -- strike and fill for each leg, one expiry -- and the net credit is
# derived from the legs. See helm/leg_entry.py for why (GS, NOW).
# --legs "115P@2.01,120P@3.02,170C@2.33,175C@1.81" --leg-expiry 2026-10-30
# names the structure for non-interactive callers (the PG board); without it
# the confirm flow prompts for each leg, defaulting to HELM's pick.
_LEGS = {"spec": None, "expiry": None}


def _leg_template(strategy, cand):
    """{(direction, type): {strike, expiration, fill, delta, iv, oi}} from one of
    HELM's candidates -- the defaults offered, and the only source of entry
    greeks, used only for a leg whose strike AND expiry match what was booked."""
    if not cand:
        return {}
    e = cand.get("expiration")
    if strategy == "IRON_CONDOR":
        return {
            ("SHORT", "PUT"): {"strike": cand["short_put"], "expiration": e,
                               "fill": cand.get("short_put_bid"), "delta": cand.get("put_delta"),
                               "iv": cand.get("put_iv"), "oi": cand.get("put_oi")},
            ("LONG", "PUT"): {"strike": cand["long_put"], "expiration": e,
                              "fill": cand.get("long_put_ask")},
            ("SHORT", "CALL"): {"strike": cand["short_call"], "expiration": e,
                                "fill": cand.get("short_call_bid"), "delta": cand.get("call_delta"),
                                "iv": cand.get("call_iv"), "oi": cand.get("call_oi")},
            ("LONG", "CALL"): {"strike": cand["long_call"], "expiration": e,
                               "fill": cand.get("long_call_ask")},
        }
    ot = cand.get("opt_type")
    return {
        ("SHORT", ot): {"strike": cand["short_strike"], "expiration": e,
                        "fill": cand.get("short_bid"), "delta": cand.get("delta"),
                        "iv": cand.get("iv"), "oi": cand.get("short_oi")},
        ("LONG", ot): {"strike": cand["long_strike"], "expiration": e,
                       "fill": cand.get("long_ask"), "delta": cand.get("long_delta"),
                       "iv": cand.get("iv"), "oi": cand.get("long_oi")},
    }


def _best_template(strategy, cands, legs_in, expiry):
    """The candidate sharing the booked expiry and the most strikes, or None."""
    best, best_n = None, 0
    for cand in cands or []:
        t = _leg_template(strategy, cand)
        n = sum(1 for l in legs_in
                if (l["direction"], l["opt_type"]) in t
                and t[(l["direction"], l["opt_type"])]["expiration"] == expiry
                and abs(float(t[(l["direction"], l["opt_type"])]["strike"]) - l["strike"]) < 1e-6)
        if n > best_n:
            best, best_n = cand, n
    return best


def _prompt_legs(strategy, tmpl, expiry_default):
    """Interactive per-leg entry: expiry, then strike and fill for each leg in
    structure order, defaulting to HELM's pick. Returns (legs, expiry) or
    (None, None) after printing why -- refuse, never substitute (W84)."""
    from rich.prompt import Prompt
    from helm import leg_entry as _le
    console.print("[dim]Enter each leg as filled at the broker. Defaults are "
                  "HELM's pick at its modeled price.[/dim]")
    exp = Prompt.ask("  Expiry (YYYY-MM-DD)", default=str(expiry_default or "")).strip()
    try:
        datetime.strptime(exp, "%Y-%m-%d")
    except ValueError:
        console.print("[red]Cannot read the expiry %r. Nothing was recorded.[/red]" % exp)
        return None, None
    legs = []
    for d, o in _le.STRUCTURES[strategy]:
        t = tmpl.get((d, o), {})
        lab = "%s %s" % (d.title(), o.lower())
        ks = Prompt.ask("  %s strike" % lab,
                        default=("%g" % float(t["strike"])) if t.get("strike") is not None else None)
        fs = Prompt.ask("  %s fill" % lab,
                        default=("%.2f" % float(t["fill"])) if t.get("fill") is not None else None)
        try:
            k = float(str(ks).replace("$", "").strip())
            f = float(str(fs).replace("$", "").strip())
        except (TypeError, ValueError):
            console.print("[red]Cannot read the %s (%r @ %r). Nothing was "
                          "recorded.[/red]" % (lab, ks, fs))
            return None, None
        legs.append({"direction": d, "opt_type": o, "strike": k, "fill": f})
    return legs, exp


def _named_legs(strategy):
    """(legs, expiry) from --legs/--leg-expiry, or (None, None) after refusing."""
    from helm import leg_entry as _le
    try:
        legs = _le.parse_spec(strategy, _LEGS["spec"])
        datetime.strptime(_LEGS["expiry"], "%Y-%m-%d")
    except ValueError as e:
        console.print("[red]Cannot book these legs: %s. Nothing was recorded.[/red]" % e)
        console.print()
        return None, None
    return legs, _LEGS["expiry"]


def _writer_legs(legs_in, expiry, tmpl, spot):
    """Leg dicts for open_multileg_with_snapshot. Fills are exactly what was
    entered. Entry greeks only where the leg is HELM's candidate leg; a leg the
    trader changed gets None rather than another contract's numbers."""
    try:
        dte = (datetime.strptime(expiry, "%Y-%m-%d").date() - datetime.now().date()).days
    except ValueError:
        dte = None
    out = []
    for l in legs_in:
        t = tmpl.get((l["direction"], l["opt_type"]), {})
        same = (t.get("expiration") == expiry and t.get("strike") is not None
                and abs(float(t["strike"]) - l["strike"]) < 1e-6)
        d = {"direction": l["direction"], "opt_type": l["opt_type"],
             "strike": l["strike"], "expiration": expiry,
             "fill_price": round(l["fill"], 4), "dte": dte, "spot": spot}
        if same:
            for k in ("delta", "iv", "oi"):
                if t.get(k) is not None:
                    d[k] = t[k]
        out.append(d)
    return out


def confirm_and_log(ticker: str, strategy: str, contracts: list, config: dict,
                    spot: Optional[float], scan_data: Optional[dict] = None,
                    pin_strike=None, pin_expiry=None):
    """
    Interactive confirm flow — user selects a contract and confirms fill price.
    Creates position + leg + entry snapshot in the database.

    pin_strike/pin_expiry (s86): name the contract instead of selecting it by
    rank. Set by --strike/--expiry, for non-interactive callers whose rank was
    computed against a board the engine has since rebuilt.
    """
    from rich.prompt import Prompt, Confirm
    from helm.cli.entry_snapshot import open_position_with_snapshot

    selected = None
    if pin_strike is not None and pin_expiry is not None:
        selected, _err = _pin_pick(contracts, pin_strike, pin_expiry)
        if selected is None:
            _pin_refusal("contract", _err, contracts)
            return

    if selected is None:
        console.print()
        console.print("[bold]Open a position?[/bold]")
        console.print("[dim]Enter rank number to select a contract, or 'n' to exit.[/dim]")
        console.print()

        while True:
            choice = Prompt.ask(
                f"Select contract",
                default="1",
                choices=[str(i+1) for i in range(len(contracts))] + ["n"],
                show_choices=False,
            )
            if choice.lower() == "n":
                console.print("[dim]No position opened.[/dim]")
                console.print()
                return

            try:
                idx = int(choice) - 1
                if 0 <= idx < len(contracts):
                    selected = contracts[idx]
                    break
            except ValueError:
                pass
            console.print("[yellow]Invalid choice. Enter a rank number or 'n'.[/yellow]")

    # Show selected contract summary
    console.print()
    console.print(Panel.fit(
        f"[bold]Selected:[/bold] {ticker} {selected['opt_type']} "
        f"${selected['strike']:.1f} {selected['expiration']} ({selected['dte']}d)\n"
        f"  Bid: ${selected['bid']:.2f}  Ask: ${selected['ask']:.2f}  "
        f"Mid: ${selected['mid']:.2f}  Delta: {selected.get('delta', '--')}  "
        f"Theta: {selected.get('theta', '--')}",
        border_style="cyan",
        title="Contract Selected"
    ))
    console.print()

    # Get actual fill price
    default_price = str(selected['mid'])
    fill_str = Prompt.ask(
        f"  Actual fill price",
        default=f"{selected['mid']:.2f}"
    )
    try:
        fill_price = float(fill_str.replace("$", "").strip())
    except ValueError:
        console.print("[red]Invalid price. Aborting.[/red]")
        return

    # Get number of contracts. HELM-110 s85: pass the ticker. Without it the
    # COVERED_CALL shares cap was unreachable on the one path that actually
    # books a position -- the board showed the cap, the confirm flow ignored it.
    # W160 (s122): CSP also gets iv/dte/spot, so its cap is the one-sigma
    # risk figure, not the pre-W160 collateral proxy.
    account_for_sizing = get_active_account()
    from helm import risk_cap as _rc_sp
    suggested, binding, size_note = suggest_contracts(
        strategy, selected["strike"], fill_price, account_for_sizing,
        ticker=ticker, iv=selected.get("iv"), dte=selected.get("dte"), spot=spot,
        spread_pct=_rc_sp.spread_pct_of(selected))
    declined_over_cap = False
    if suggested <= 0:
        console.print()
        if strategy == "COVERED_CALL":
            console.print(
                f"[red]Cannot size {strategy} on {ticker}.[/red] "
                f"stock_positions holds no round lot for this name, so a call here "
                f"would be naked, not covered."
            )
            console.print(
                "[dim]Record the shares (helm stock) if you do own them, or choose "
                "a strategy that does not require them.[/dim]"
            )
            console.print()
            return
        # W160 (CSP) / W201 (long call): ONE contract already over the cap.
        # The real book is Russ's (HELM-193): HELM says no and records nothing
        # by default; a typed count is his override, and the override is
        # written to the position's notes (Russ, 2026-09-27 -- CSPs now match).
        declined_over_cap = True
        console.print(f"[red]Declined:[/red] {size_note}.")
        if binding == _rc_sp.W189_SPREAD:
            console.print("[dim]Another strike or expiry with a tighter market, or skip "
                          "it.[/dim]")
        elif binding in _rc_sp.SLEEVE_BINDINGS:
            console.print("[dim]Room comes back as positions close; or skip it.[/dim]")
        elif strategy == "CSP":
            console.print("[dim]A put spread takes this with the $5,000 as its max "
                          "loss, or skip it.[/dim]")
        console.print("[dim]Nothing is recorded unless you type a contract count "
                      "to override.[/dim]")
    elif size_note:
        console.print(f"  [dim]{size_note[0].upper() + size_note[1:]}.[/dim]")
    contracts_str = Prompt.ask(
        f"  Number of contracts",
        default=str(suggested)
    )
    try:
        num_contracts = int(contracts_str)
    except ValueError:
        # HELM-152 (W84): REFUSE, never substitute. This branch used to
        # read `num_contracts = suggested`, and that is precisely how GM
        # entered the book at 5 contracts when 10 were bought: a
        # prompt-order shift put a non-integer here and the CLI sized
        # the position itself, silently. A position booked at a size
        # nobody chose is worse than no position at all.
        console.print("[red]Cannot read the contract count: "
                      "%r[/red]" % (contracts_str,))
        console.print("[dim]Refusing rather than sizing this myself. "
                      "Nothing was recorded.[/dim]")
        console.print()
        return
    from helm import risk_cap as _rc_ov
    if num_contracts <= 0:
        console.print("[dim]Nothing was recorded"
                      + (" -- declined (%s)." % _rc_ov.rule_for(strategy, binding) if declined_over_cap
                         else " -- zero contracts.") + "[/dim]")
        console.print()
        return
    override_note = None
    # s134: typing MORE than a sleeve-limited suggestion is also an override.
    over_room = (not declined_over_cap and binding in _rc_ov.SLEEVE_BINDINGS
                 and num_contracts > suggested)
    if declined_over_cap or over_room:
        console.print(f"  [yellow]Override:[/yellow] "
                      f"{_rc_ov.override_line(strategy, binding, num_contracts)}.")
        override_note = _rc_ov.override_note(strategy, binding, num_contracts, size_note)

    # Final confirmation
    total_premium = round(fill_price * 100 * num_contracts, 2)
    direction = config["direction"]
    premium_label = f"collect ${total_premium:.0f}" if direction == "SHORT" else f"pay ${total_premium:.0f}"

    console.print()
    if not _expectation_holds(num_contracts, fill_price):
        return
    if not Confirm.ask(
        f"  Open [bold]{num_contracts}x {ticker} {selected['opt_type']} "
        f"${selected['strike']:.1f} {selected['expiration']}[/bold] "
        f"@ ${fill_price:.2f} ({premium_label})?",
        default=True
    ):
        console.print("[dim]Cancelled.[/dim]")
        console.print()
        return

    # Add spot to contract for snapshot
    selected["spot"] = spot
    # HELM-017: stamp config-authoritative direction onto the selected contract so single-leg longs are not persisted with the fetch_chain_from_ibkr SHORT placeholder (entry_snapshot reads contract['direction'])
    selected["direction"] = config["direction"]

    # Open position with full entry snapshot
    console.print()
    console.print("[dim]Recording position...[/dim]")
    try:
        pos_id, leg_id, snap_id = open_position_with_snapshot(
            ticker=ticker,
            strategy=strategy,
            contract=selected,
            fill_price=fill_price,
            contracts=num_contracts,
            scan_data=scan_data,
            # W97 (s101): a pinned booking is not a screen
            # recommendation. W19 grades which screens produce good
            # outcomes, so do not credit one with a trade it never
            # proposed.
            origin_screen=(
                "MANUAL_PIN"
                if (pin_strike is not None and pin_expiry is not None)
                else None
            ),
            notes_extra=_with_spread_override_note(override_note, strategy, selected),
        )

        net_premium = fill_price * 100 * num_contracts
        if direction == "LONG":
            net_premium = -net_premium

        console.print()
        console.print(Panel(
            f"[bold green]Position Opened[/bold green]\n\n"
            f"  Ticker:     [bold cyan]{ticker}[/bold cyan]  {strategy}\n"
            f"  Contract:   {selected['opt_type']} ${selected['strike']:.1f} "
            f"{selected['expiration']} ({selected['dte']}d)\n"
            f"  Contracts:  {num_contracts}\n"
            f"  Fill price: ${fill_price:.2f}\n"
            f"  Premium:    [green]${abs(net_premium):.0f} {'collected' if direction == 'SHORT' else 'paid'}[/green]\n\n"
            f"  Position ID: [dim]{pos_id}[/dim]\n"
            f"  Snapshot:    [dim]{snap_id}[/dim]\n\n"
            f"[dim]Entry context captured. Run [bold]helm check {ticker}[/bold] to monitor.[/dim]",
            title="✓ Trade Logged",
            border_style="green"
        ))
        console.print()

    except Exception as e:
        import traceback
        console.print(f"[red]Error opening position:[/red] {e}")
        traceback.print_exc()





def confirm_spread(ticker: str, strategy: str, spreads: list, config: dict,
                   spot: float, args: list, best: dict = None, suggested: int = 1,
                   pin_strike=None, pin_expiry=None, pin_long=None):
    """Interactive confirm flow for credit verticals (per-leg since s126).

    s126 (Russ, 2026-10-03): both legs are entered as filled -- one expiry,
    then strike and fill for each -- and the net credit is derived from them.
    Before s126 this asked for the net alone, priced the long at the modeled
    ask and the short at net + ask, and booked HELM's strikes and expiry.
    `--legs`/`--leg-expiry` name the legs for non-interactive callers.

    pin_strike/pin_expiry name the SHORT leg (--strike/--expiry); --long-strike
    disambiguates when two widths share a short strike. They choose the
    STARTING spread whose legs are offered as defaults.
    """
    from rich.prompt import Prompt, Confirm
    from rich.panel import Panel
    from helm import leg_entry as _le
    if strategy not in ("BEAR_CALL_SPREAD", "BULL_PUT_SPREAD"):
        console.print()
        console.print(f"[yellow]Note:[/yellow] --confirm logging for {strategy} is not wired yet.")
        console.print("[dim]Only BEAR_CALL_SPREAD / BULL_PUT_SPREAD record via --confirm today. Do not use helm activity for spreads (it misclassifies the legs).[/dim]")
        console.print()
        return
    pretty = strategy.replace("_", " ").title()

    named = _LEGS.get("spec") is not None
    b = None
    if named:
        legs_in, exp = _named_legs(strategy)
        if legs_in is None:
            return
        b = _best_template(strategy, spreads, legs_in, exp)
        console.print()
        console.print(Panel.fit(
            f"[bold]Logging:[/bold] {ticker} {pretty} {exp}\n  "
            + _le.describe(legs_in).replace(" · ", "\n  ")
            + f"\n  Net credit from the legs: ${_le.net_credit(legs_in):.2f}/share",
            border_style="cyan", title=f"Confirm {pretty}"))
        console.print()
    else:
        if not spreads:
            console.print("[yellow]No spreads to open.[/yellow]")
            console.print("[dim]To log one HELM did not propose, name its legs: "
                          "--legs 95P@2.40,90P@1.10 --leg-expiry YYYY-MM-DD[/dim]")
            console.print()
            return
        if pin_strike is not None and pin_expiry is not None:
            b, _err = _pin_pick(spreads, pin_strike, pin_expiry,
                                strike_key="short_strike", long_key="long_strike",
                                pin_long=pin_long)
            if b is None:
                _pin_refusal("spread", _err, spreads, strike_key="short_strike")
                return
        if b is None:
            console.print()
            console.print(f"[bold]Open a {pretty}?[/bold]")
            console.print("[dim]Enter rank number to start from, or 'n' to exit. "
                          "You enter each leg as filled next.[/dim]")
            console.print()
            while True:
                choice = Prompt.ask("Select spread", default="1", choices=[str(i + 1) for i in range(len(spreads))] + ["n"], show_choices=False)
                if choice.lower() == "n":
                    console.print("[dim]No position opened.[/dim]")
                    console.print()
                    return
                try:
                    idx = int(choice) - 1
                    if 0 <= idx < len(spreads):
                        b = spreads[idx]
                        break
                except ValueError:
                    pass
                console.print("[yellow]Invalid choice. Enter a rank number or 'n'.[/yellow]")
        cwp = b.get("credit_to_width_pct", b.get("cw_pct", 0)) or 0
        console.print()
        console.print(Panel.fit(f"[bold]Selected:[/bold] {ticker} {pretty} {b['expiration']} ({b.get('dte', 0)}d)\n  Short ${b['short_strike']:.0f} {b['opt_type']} / Long ${b['long_strike']:.0f} {b['opt_type']}\n  Modeled net credit: ${b['net_credit']:.2f}/contract  |  Max loss: ${b['max_loss']:.2f}/contract\n  Width: ${b['width']:.0f}  |  Credit/width: {cwp:.0f}%", border_style="cyan", title=f"Confirm {pretty}"))
        console.print()

    tmpl = _leg_template(strategy, b)
    ml_con = ((_le.width(legs_in) - _le.net_credit(legs_in)) if named else b["max_loss"])
    suggested_n = suggested or 1
    try:
        from helm.db import get_conn as _gcv
        from helm import risk_cap as _rcv
        _cv = _gcv()
        _acct_id_v = get_active_account()
        acctv = _cv.execute("SELECT portfolio_value FROM accounts WHERE id = ?", (_acct_id_v,)).fetchone()
        settingsv = _cv.execute(
            "SELECT risk_pct_per_trade FROM strategy_settings WHERE account_id=? AND strategy=?",
            (_acct_id_v, strategy)).fetchone()
        _cv.close()
        if acctv and acctv[0] and ml_con:
            _risk_pct_v = (settingsv[0] if settingsv and settingsv[0] else 0.05)
            _n_v, _b_v = _rcv.capped_contracts(ml_con * 100, portfolio_value=acctv[0],
                                               risk_pct=_risk_pct_v, ceiling=20)
            suggested_n = max(_n_v, 1)
    except Exception:
        pass
    contracts_str = Prompt.ask("  Number of contracts", default=str(suggested_n))
    try:
        num_contracts = int(contracts_str)
    except ValueError:
        # HELM-152 (W84): REFUSE, never substitute. This branch used to
        # read `num_contracts = suggested_n`, and that is precisely how GM
        # entered the book at 5 contracts when 10 were bought: a
        # prompt-order shift put a non-integer here and the CLI sized
        # the position itself, silently. A position booked at a size
        # nobody chose is worse than no position at all.
        console.print("[red]Cannot read the contract count: "
                      "%r[/red]" % (contracts_str,))
        console.print("[dim]Refusing rather than sizing this myself. "
                      "Nothing was recorded.[/dim]")
        console.print()
        return
    if not named:
        legs_in, exp = _prompt_legs(strategy, tmpl, b["expiration"])
        if legs_in is None:
            console.print()
            return
    err = _le.validate(strategy, legs_in)
    if err:
        console.print("[red]Cannot book this spread: %s. Nothing was recorded.[/red]" % err)
        console.print()
        return
    net_credit = round(_le.net_credit(legs_in), 2)
    total_credit_amt = round(net_credit * 100 * num_contracts, 2)
    pf = _le.position_fields(legs_in, num_contracts)
    max_risk = pf["max_loss"]
    if b is not None:
        console.print(f"  [dim]Net credit from the legs: ${net_credit:.2f}/share "
                      f"(HELM modeled ${b['net_credit']:.2f})[/dim]")
    console.print()
    if not _expectation_holds(num_contracts, net_credit):
        return
    if not Confirm.ask(f"  Open [bold]{num_contracts}x {ticker} {pretty} {exp}[/bold]: {_le.describe(legs_in)} = net ${net_credit:.2f} (collect ${total_credit_amt:.0f})?", default=True):
        console.print("[dim]Cancelled.[/dim]")
        console.print()
        return
    legs = _writer_legs(legs_in, exp, tmpl, spot)
    console.print()
    console.print("[dim]Recording position...[/dim]")
    try:
        from helm.cli.entry_snapshot import open_multileg_with_snapshot
        pos_id, leg_ids, snap_id = open_multileg_with_snapshot(ticker=ticker, strategy=strategy, legs=legs, contracts=num_contracts, spot=spot, scan_data=None, book="REAL", position_fields=pf, pricing_source="ibkr")
    except Exception as e:
        console.print(f"[red]Failed to record position:[/red] {e}")
        import traceback
        traceback.print_exc()
        return
    console.print()
    console.print(Panel(f"[bold green]Position Opened[/bold green]\n\n  Ticker:   [bold cyan]{ticker}[/bold cyan]  {pretty}\n  Legs:     {_le.describe(legs_in, exp)}\n  Net credit: ${net_credit:.2f}/contract  (collected ${total_credit_amt:.0f})\n  Size:     {num_contracts} spread(s)  max risk ${max_risk:.0f}\n  Position: [dim]{pos_id}[/dim]", border_style="green"))
    console.print("SPREAD logged %s" % pos_id)
    console.print()


def display_spreads(ticker: str, strategy: str, config: dict, spreads: list,
                    spot: float, atr: float, account_id: str, args: list):
    """Display two-leg spread evaluation results."""
    label = config["label"]
    opt_type = config["option_type"]
    is_bull = strategy == "BULL_PUT_SPREAD"

    console.print()
    if spot:
        atr_str = f"  ATR(14): ${atr:.2f}  →  1-ATR: ${spot-atr:.2f}  2-ATR: ${spot-2*atr:.2f}" if atr else ""
        console.print(f"  Spot: [bold]${spot:.2f}[/bold]{atr_str}")
        console.print()

    t = Table(box=box.SIMPLE_HEAD, show_header=True, padding=(0,1), width=170)
    t.add_column("Rank",    width=5, no_wrap=True)
    t.add_column("Exp",     width=6, no_wrap=True)
    t.add_column("DTE",     justify="right", width=5, no_wrap=True)
    t.add_column("Short",   justify="right", width=7, no_wrap=True)
    t.add_column("Long",    justify="right", width=7, no_wrap=True)
    t.add_column("Width",   justify="right", width=6, no_wrap=True)
    t.add_column("Credit",  justify="right", width=8, no_wrap=True)
    t.add_column("MaxLoss", justify="right", width=8, no_wrap=True)
    t.add_column("MaxGain", justify="right", width=8, no_wrap=True)
    t.add_column("C/W%",    justify="right", width=6, no_wrap=True)
    t.add_column("R/R",     justify="right", width=5, no_wrap=True)
    t.add_column("Delta",   justify="right", width=7, no_wrap=True)
    t.add_column("IV%",     justify="right", width=5, no_wrap=True)
    t.add_column("OI",      justify="right", width=7, no_wrap=True)
    t.add_column("Score",   justify="right", width=6, no_wrap=True)
    t.add_column("Contracts", justify="right", width=9, no_wrap=True)

    for rank, s in enumerate(spreads, 1):
        rank_str = "[green]#1[/green]" if rank==1 else "[cyan]#2[/cyan]" if rank==2 else f"#{rank}"
        cw_color = "green" if s["credit_to_width_pct"] >= 25 else "yellow" if s["credit_to_width_pct"] >= 15 else "red"
        rr_color = "green" if s["rr_ratio"] >= 0.40 else "yellow" if s["rr_ratio"] >= 0.25 else "red"

        # Sizing (W160): max loss IS the spread's W160 risk figure --
        # capped at $5,000/trade, the 5% cash ceiling behind it.
        suggested = 1
        try:
            from helm.db import get_conn as _gc
            from helm import risk_cap as _rc
            _c = _gc()
            settings = _c.execute("SELECT risk_pct_per_trade FROM strategy_settings WHERE account_id=? AND strategy=?",
                                  (account_id, strategy)).fetchone()
            acct = _c.execute("SELECT portfolio_value FROM accounts WHERE id=?", (account_id,)).fetchone()
            _c.close()
            if settings and acct:
                risk_pct = settings[0] or 0.05
                _n, _b = _rc.capped_contracts(s["max_loss"] * 100, portfolio_value=(acct[0] or 0),
                                              risk_pct=risk_pct, ceiling=20)
                suggested = max(_n, 1)
        except Exception:
            pass

        t.add_row(
            rank_str,
            s["expiration"][5:],
            str(s["dte"]),
            f"${s['short_strike']:.0f}",
            f"${s['long_strike']:.0f}",
            f"${s['width']:.0f}",
            f"${s['net_credit']:.2f}",
            f"[red]${s['max_loss']:.2f}[/red]",
            f"[green]${s['max_gain']:.2f}[/green]",
            f"[{cw_color}]{s['credit_to_width_pct']:.0f}%[/{cw_color}]",
            f"[{rr_color}]{s['rr_ratio']:.2f}[/{rr_color}]",
            f"{s['delta']:.3f}" if s.get("delta") else "--",
            f"{s['iv']:.0f}%" if s.get("iv") else "--",
            f"{s['oi']:,}",
            f"{s['score']:.0f}",
            f"[bold]{suggested}[/bold]",
        )

    console.print(f"[bold]Top {len(spreads)} spreads — {ticker} {label}[/bold]")
    console.print()
    console.print(t)
    console.print()

    # Best spread summary
    best = spreads[0]
    suggested_best = 1
    _best_binding = None
    _best_note = None
    try:
        from helm.db import get_conn as _gc2
        from helm import risk_cap as _rc2
        _c2 = _gc2()
        settings2 = _c2.execute("SELECT risk_pct_per_trade FROM strategy_settings WHERE account_id=? AND strategy=?",
                                (account_id, strategy)).fetchone()
        acct2 = _c2.execute("SELECT portfolio_value FROM accounts WHERE id=?", (account_id,)).fetchone()
        _c2.close()
        if settings2 and acct2:
            _n, _best_binding = _rc2.capped_contracts(
                best["max_loss"] * 100, portfolio_value=(acct2[0] or 0),
                risk_pct=(settings2[0] or 0.05), ceiling=20)
            # Still floors to 1 (W201 did not decide spreads) -- but says so.
            suggested_best, _best_binding, _best_note = _rc2.size_decision(
                strategy, _n, _best_binding, best["max_loss"] * 100)
    except Exception:
        pass

    total_credit = round(best["net_credit"] * 100 * suggested_best, 0)
    total_risk = round(best["max_loss"] * 100 * suggested_best, 0)
    _cap_note = f" ({_best_note})" if _best_note else ""

    console.print(Panel(
        f"[bold green]Top pick:[/bold green] {ticker} {opt_type} "
        f"${best['short_strike']:.0f}/{best['long_strike']:.0f} spread "
        f"{best['expiration']} ({best['dte']}d)\n"
        f"  Sell ${best['short_strike']:.0f} {opt_type} @ ${best['short_mid']:.2f}  |  "
        f"Buy ${best['long_strike']:.0f} {opt_type} @ ${best['long_mid']:.2f}\n"
        f"  Net credit: [green]${best['net_credit']:.2f}/contract[/green]  |  "
        f"Max loss: [red]${best['max_loss']:.2f}/contract[/red]  |  "
        f"Width: ${best['width']:.0f}\n"
        f"  Credit/width: {best['credit_to_width_pct']:.0f}%  |  "
        f"R/R: {best['rr_ratio']:.2f}  |  Delta: {best.get('delta', '--')}\n\n"
        f"  Suggested: [bold]{suggested_best} spread(s)[/bold]{_cap_note}  |  "
        f"Collect: [green]${total_credit:.0f}[/green]  |  "
        f"Max risk: [red]${total_risk:.0f}[/red]\n\n"
        f"[dim]To open: [bold]helm open {ticker} {strategy} --confirm[/bold][/dim]",
        title="Recommendation",
        border_style="green"
    ))
    console.print()

    # --confirm flow for spreads
    if "--confirm" in args:
        confirm_spread(ticker, strategy, spreads, config, spot, args, best=best,
                       suggested=suggested_best, pin_strike=pin_strike,
                       pin_expiry=pin_expiry, pin_long=pin_long)




def evaluate_condors(ticker: str, strategy: str, config: dict,
                     dte_target: int = None, top_n: int = 6) -> list:
    """
    Evaluate iron condor contracts.
    Combines a bull put spread (below) + bear call spread (above).
    Reuses evaluate_spreads logic for each wing.
    """
    import yfinance as yf
    import math

    # HELM-135 (W71): the same resolved band as evaluate_contracts uses.
    # Applied to EVERY sell-side evaluator, not just the single-leg one --
    # a fix that lands on one path and not its siblings is exactly what
    # produced the condor loss documented above.
    from helm.entry_bands import effective_bands as _eff_bands
    _bands, _band_notes = _eff_bands(strategy, config)
    delta_min = _bands["delta_min"]
    delta_max = _bands["delta_max"]
    delta_sweet = config["delta_sweet"]
    dte_min = _bands["dte_min"]
    dte_max = _bands["dte_max"]
    widths      = config.get("spread_widths", [5, 10, 15, 20])

    if dte_target:
        dte_min = max(7, dte_target - 7)
        dte_max = dte_target + 7
    # HELM-106: a targeted DTE may not undercut the management line either
    dte_min = _entry_dte_floor(strategy, dte_min)

    tk = yf.Ticker(ticker)
    info = tk.fast_info
    spot = getattr(info, "last_price", None)
    if not spot:
        hist = tk.history(period="5d")
        spot = float(hist["Close"].iloc[-1]) if not hist.empty else None
    if not spot:
        raise ValueError(f"Cannot fetch price for {ticker}")

    today = __import__("datetime").date.today()
    expirations = tk.options
    target_exps = []
    for exp in expirations:
        d = (__import__("datetime").datetime.strptime(exp, "%Y-%m-%d").date() - today).days
        if dte_min <= d <= dte_max:
            target_exps.append((exp, d))

    if not target_exps:
        raise ValueError(f"No expiries in {dte_min}-{dte_max} DTE range")

    condors = []

    for exp, days in target_exps:
        try:
            chain = tk.option_chain(exp)
            puts  = chain.puts
            calls = chain.calls

            def build_strike_data(df):
                data = {}
                for _, row in df.iterrows():
                    s = float(row["strike"])
                    bid = row.get("bid", 0) or 0
                    ask = row.get("ask", 0) or 0
                    if float(bid) > 0 and float(ask) > 0:
                        data[s] = {
                            "bid": round(float(bid), 2),
                            "ask": round(float(ask), 2),
                            "mid": round((float(bid)+float(ask))/2, 2),
                            "iv":  round(float(row.get("impliedVolatility",0) or 0)*100, 1),
                            "oi":  oi_int(row.get("openInterest")),
                        }
                return data

            put_data  = build_strike_data(puts)
            call_data = build_strike_data(calls)

            def compute_delta(strike, opt_type, iv_pct):
                try:
                    iv = iv_pct / 100
                    T = days / 365.0
                    S, K, r = spot, strike, 0.045
                    d1 = (math.log(S/K) + (r + 0.5*iv**2)*T) / (iv*math.sqrt(T))
                    from scipy.stats import norm
                    return abs(norm.cdf(d1) - 1) if opt_type == "PUT" else norm.cdf(d1)
                except Exception:
                    return None

            # Find short put candidates (OTM puts below spot)
            put_shorts = []
            for strike, data in sorted(put_data.items()):
                if strike >= spot: continue
                if data["oi"] < 100: continue
                delta = compute_delta(strike, "PUT", data["iv"])
                if delta and delta_min <= delta <= delta_max:
                    put_shorts.append({"strike": strike, "delta": delta, **data})

            # Find short call candidates (OTM calls above spot)
            call_shorts = []
            for strike, data in sorted(call_data.items()):
                if strike <= spot: continue
                if data["oi"] < 100: continue
                delta = compute_delta(strike, "CALL", data["iv"])
                if delta and delta_min <= delta <= delta_max:
                    call_shorts.append({"strike": strike, "delta": delta, **data})

            if not put_shorts or not call_shorts:
                continue

            # Sort by delta proximity to sweet spot
            d_mid = sum(delta_sweet) / 2
            put_shorts.sort(key=lambda x: abs(x["delta"] - d_mid))
            call_shorts.sort(key=lambda x: abs(x["delta"] - d_mid))

            # Pair top 2 puts x top 2 calls x each width
            for ps in put_shorts[:2]:
                for cs in call_shorts[:2]:
                    for width in widths:
                        # Put spread: short put at ps["strike"], long put at ps["strike"] - width
                        long_put_strike = round(ps["strike"] - width, 0)
                        if long_put_strike not in put_data:
                            available = [s for s in put_data if s < ps["strike"]]
                            if not available: continue
                            long_put_strike = min(available, key=lambda s: abs(s-(ps["strike"]-width)))

                        # Call spread: short call at cs["strike"], long call at cs["strike"] + width
                        long_call_strike = round(cs["strike"] + width, 0)
                        if long_call_strike not in call_data:
                            available = [s for s in call_data if s > cs["strike"]]
                            if not available: continue
                            long_call_strike = min(available, key=lambda s: abs(s-(cs["strike"]+width)))

                        if long_put_strike not in put_data or long_call_strike not in call_data:
                            continue

                        lp = put_data[long_put_strike]
                        lc = call_data[long_call_strike]

                        put_credit  = round(ps["mid"] - lp["mid"], 2)
                        call_credit = round(cs["mid"] - lc["mid"], 2)
                        if put_credit <= 0 or call_credit <= 0:
                            continue

                        total_credit = round(put_credit + call_credit, 2)
                        put_width    = round(ps["strike"] - long_put_strike, 2)
                        call_width   = round(long_call_strike - cs["strike"], 2)
                        max_loss     = round(max(put_width, call_width) - total_credit, 2)
                        if max_loss <= 0: continue

                        rr_ratio = round(total_credit / max_loss, 2)
                        cw_pct   = round(total_credit / max(put_width, call_width) * 100, 1)

                        # Score
                        score = 0.0
                        for leg_delta in [ps["delta"], cs["delta"]]:
                            if delta_sweet[0] <= leg_delta <= delta_sweet[1]: score += 20
                            elif (delta_sweet[0]-0.05) <= leg_delta <= (delta_sweet[1]+0.05): score += 10
                        if cw_pct >= 25: score += 20
                        elif cw_pct >= 15: score += 10
                        if rr_ratio >= 0.40: score += 15
                        elif rr_ratio >= 0.25: score += 8
                        for oi in [ps["oi"], cs["oi"]]:
                            if oi >= 1000: score += 8
                            elif oi >= 500: score += 4

                        condors.append({
                            "ticker": ticker,
                            "strategy": strategy,
                            "expiration": exp,
                            "dte": days,
                            # Put spread
                            "short_put": ps["strike"],
                            "long_put": long_put_strike,
                            "put_width": put_width,
                            "put_credit": put_credit,
                            "put_delta": ps["delta"],
                            "put_iv": ps["iv"],
                            "put_oi": ps["oi"],
                            # Call spread
                            "short_call": cs["strike"],
                            "long_call": long_call_strike,
                            "call_width": call_width,
                            "call_credit": call_credit,
                            "call_delta": cs["delta"],
                            "call_iv": cs["iv"],
                            "call_oi": cs["oi"],
                            # Conservative per-leg fills (short -> bid, long -> ask)
                            "short_put_bid": ps["bid"],
                            "long_put_ask": lp["ask"],
                            "short_call_bid": cs["bid"],
                            "long_call_ask": lc["ask"],
                            # Combined
                            "total_credit": total_credit,
                            "max_loss": max_loss,
                            "rr_ratio": rr_ratio,
                            "cw_pct": cw_pct,
                            "score": round(score, 1),
                        })

        except Exception:
            continue

    # Deduplicate and sort
    seen = set()
    unique = []
    for c in sorted(condors, key=lambda x: -x["score"]):
        key = (c["expiration"], c["short_put"], c["short_call"])
        if key not in seen:
            seen.add(key)
            unique.append(c)

    return unique[:top_n]


def confirm_condor(ticker: str, strategy: str, condors: list, config: dict,
                   spot: float, args: list):
    """
    Interactive confirm flow for iron condors (HELM-013; per-leg since s126).

    s126 (Russ, 2026-10-03): the four legs are entered as filled -- one expiry,
    then strike and fill for each leg -- and the net credit is DERIVED from
    them. Before s126 this asked for the net alone, scaled the modeled short
    bids to match it, and took strikes and expiry from HELM's pick, so a condor
    placed with other strikes or another expiry was booked as HELM's pick (NOW,
    2026-09-24) and every leg price was manufactured (GS, LRCX). `--legs` /
    `--leg-expiry` name the legs for non-interactive callers; then no rank is
    selected and the candidates serve only as the source of entry greeks.

    Writes one Position + 4 legs + snapshot + OPENED event in a single
    transaction via open_multileg_with_snapshot.
    """
    from rich.prompt import Prompt, Confirm
    from helm.cli.entry_snapshot import open_multileg_with_snapshot
    from helm import leg_entry as _le

    named = _LEGS.get("spec") is not None
    c = None
    if named:
        legs_in, exp = _named_legs(strategy)
        if legs_in is None:
            return
        c = _best_template(strategy, condors, legs_in, exp)
        console.print()
        console.print(Panel.fit(
            f"[bold]Logging:[/bold] {ticker} Iron Condor {exp}\n  "
            + _le.describe(legs_in).replace(" · ", "\n  ")
            + f"\n  Net credit from the legs: ${_le.net_credit(legs_in):.2f}/share",
            border_style="cyan", title="Confirm Iron Condor"))
        console.print()
    else:
        if not condors:
            console.print("[yellow]No condors to open.[/yellow]")
            console.print("[dim]To log one HELM did not propose, name its legs: "
                          "--legs 115P@2.01,120P@3.02,170C@2.33,175C@1.81 "
                          "--leg-expiry YYYY-MM-DD[/dim]")
            console.print()
            return
        console.print()
        console.print("[bold]Open an iron condor?[/bold]")
        console.print("[dim]Enter rank number to start from, or 'n' to exit. "
                      "You enter each leg as filled next.[/dim]")
        console.print()
        while True:
            choice = Prompt.ask(
                "Select condor",
                default="1",
                choices=[str(i + 1) for i in range(len(condors))] + ["n"],
                show_choices=False,
            )
            if choice.lower() == "n":
                console.print("[dim]No position opened.[/dim]")
                console.print()
                return
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(condors):
                    c = condors[idx]
                    break
            except ValueError:
                pass
            console.print("[yellow]Invalid choice. Enter a rank number or 'n'.[/yellow]")

        width0 = max(c["put_width"], c["call_width"])
        console.print()
        console.print(Panel.fit(
            f"[bold]Selected:[/bold] {ticker} Iron Condor {c['expiration']} ({c['dte']}d)\n"
            f"  Put spread:  Long ${c['long_put']:.0f} / Short ${c['short_put']:.0f}  "
            f"(delta {c['put_delta']:.3f})\n"
            f"  Call spread: Short ${c['short_call']:.0f} / Long ${c['long_call']:.0f}  "
            f"(delta {c['call_delta']:.3f})\n"
            f"  Modeled net credit: ${c['total_credit']:.2f}/contract  |  "
            f"Max loss: ${c['max_loss']:.2f}/contract\n"
            f"  Width: ${width0:.0f}  |  Credit/width: {c['cw_pct']:.0f}%  |  R/R: {c['rr_ratio']:.2f}",
            border_style="cyan", title="Confirm Iron Condor",
        ))
        console.print()

    tmpl = _leg_template(strategy, c)

    # Number of contracts (W160: max_loss IS the condor's risk figure --
    # capped at $5,000/trade, the 5% cash ceiling behind it). Named legs size
    # on their own max loss; a rank sizes on the candidate's.
    ml_share = ((_le.width(legs_in) - _le.net_credit(legs_in)) if named
                else c["max_loss"])
    suggested = 1
    try:
        from helm.db import get_conn as _gc
        from helm import risk_cap as _rc
        _c = _gc()
        _acct_id = get_active_account()
        acct = _c.execute(
            "SELECT portfolio_value FROM accounts WHERE id = ?", (_acct_id,)
        ).fetchone()
        settings = _c.execute(
            "SELECT risk_pct_per_trade FROM strategy_settings WHERE account_id=? AND strategy=?",
            (_acct_id, strategy)).fetchone()
        _c.close()
        if acct and acct[0] and ml_share:
            _risk_pct = (settings[0] if settings and settings[0] else 0.05)
            _n, _b = _rc.capped_contracts(ml_share * 100, portfolio_value=acct[0],
                                          risk_pct=_risk_pct, ceiling=20)
            suggested = max(_n, 1)
    except Exception:
        pass
    contracts_str = Prompt.ask("  Number of contracts", default=str(suggested))
    try:
        num_contracts = int(contracts_str)
    except ValueError:
        # HELM-152 (W84): REFUSE, never substitute. This branch used to
        # read `num_contracts = suggested`, and that is precisely how GM
        # entered the book at 5 contracts when 10 were bought: a
        # prompt-order shift put a non-integer here and the CLI sized
        # the position itself, silently. A position booked at a size
        # nobody chose is worse than no position at all.
        console.print("[red]Cannot read the contract count: "
                      "%r[/red]" % (contracts_str,))
        console.print("[dim]Refusing rather than sizing this myself. "
                      "Nothing was recorded.[/dim]")
        console.print()
        return

    if not named:
        legs_in, exp = _prompt_legs(strategy, tmpl, c["expiration"])
        if legs_in is None:
            console.print()
            return

    err = _le.validate(strategy, legs_in)
    if err:
        console.print("[red]Cannot book this condor: %s. Nothing was recorded.[/red]" % err)
        console.print()
        return
    net_credit = round(_le.net_credit(legs_in), 2)
    total_credit_amt = round(net_credit * 100 * num_contracts, 2)
    if c is not None:
        console.print(f"  [dim]Net credit from the legs: ${net_credit:.2f}/share "
                      f"(HELM modeled ${c['total_credit']:.2f})[/dim]")
    console.print()
    if not _expectation_holds(num_contracts, net_credit):
        return
    if not Confirm.ask(
        f"  Open [bold]{num_contracts}x {ticker} Iron Condor {exp}[/bold]: "
        f"{_le.describe(legs_in)} = net ${net_credit:.2f} (collect ${total_credit_amt:.0f})?",
        default=True,
    ):
        console.print("[dim]Cancelled.[/dim]")
        console.print()
        return

    legs = _writer_legs(legs_in, exp, tmpl, spot)
    position_fields = _le.position_fields(legs_in, num_contracts)

    # Live `helm open` sources its chain from IBKR (see "Data: IBKR live" header).
    pricing_source = "ibkr"

    console.print()
    console.print("[dim]Recording position...[/dim]")
    try:
        pos_id, leg_ids, snap_ids = open_multileg_with_snapshot(
            ticker=ticker,
            strategy=strategy,
            legs=legs,
            contracts=num_contracts,
            spot=spot,
            scan_data=None,
            book="REAL",
            position_fields=position_fields,
            pricing_source=pricing_source,
        )
    except Exception as e:
        console.print(f"[red]Failed to record position: {e}[/red]")
        console.print()
        return

    console.print()
    console.print(Panel(
        f"[bold green]Position Opened[/bold green]\n\n"
        f"  Ticker:      [bold cyan]{ticker}[/bold cyan]  {strategy}\n"
        f"  Legs:        {_le.describe(legs_in, exp)}\n"
        f"  Contracts:   {num_contracts}\n"
        f"  Net credit:  [green]${net_credit:.2f}/contract[/green]  (collected ${total_credit_amt:.0f})\n"
        f"  Max loss:    [red]${position_fields['max_loss']:.0f}[/red]\n"
        f"  Break-evens: ${position_fields['breakeven_low']:.2f} / ${position_fields['breakeven_high']:.2f}\n"
        f"  Position:    [dim]{pos_id}[/dim]",
        border_style="green", title="Opened",
    ))
    console.print("CONDOR logged %s" % pos_id)
    console.print()


def display_condors(ticker: str, strategy: str, config: dict, condors: list,
                    spot: float, atr: float, account_id: str, args: list):
    """Display iron condor evaluation results."""

    console.print()
    if spot:
        atr_str = f"  ATR(14): ${atr:.2f}  →  Put wing: ${spot-atr:.2f}  Call wing: ${spot+atr:.2f}" if atr else ""
        console.print(f"  Spot: [bold]${spot:.2f}[/bold]{atr_str}")
        console.print()

    t = Table(box=box.SIMPLE_HEAD, show_header=True, padding=(0,1), width=190)
    t.add_column("Rank",      width=5,  no_wrap=True)
    t.add_column("Exp",       width=6,  no_wrap=True)
    t.add_column("DTE",       justify="right", width=4)
    t.add_column("Long Put",  justify="right", width=9)
    t.add_column("Short Put", justify="right", width=10)
    t.add_column("Short Call",justify="right", width=11)
    t.add_column("Long Call", justify="right", width=10)
    t.add_column("Width",     justify="right", width=6)
    t.add_column("Credit",    justify="right", width=8)
    t.add_column("MaxLoss",   justify="right", width=8)
    t.add_column("C/W%",      justify="right", width=6)
    t.add_column("R/R",       justify="right", width=5)
    t.add_column("Put Δ",     justify="right", width=7)
    t.add_column("Call Δ",    justify="right", width=7)
    t.add_column("Score",     justify="right", width=6)
    t.add_column("Contracts", justify="right", width=10)

    for rank, c in enumerate(condors, 1):
        rank_str = "[green]#1[/green]" if rank==1 else "[cyan]#2[/cyan]" if rank==2 else f"#{rank}"
        cw_color = "green" if c["cw_pct"] >= 25 else "yellow" if c["cw_pct"] >= 15 else "red"
        rr_color = "green" if c["rr_ratio"] >= 0.40 else "yellow" if c["rr_ratio"] >= 0.25 else "red"

        suggested = 1
        try:
            from helm.db import get_conn as _gc
            from helm import risk_cap as _rc
            _c = _gc()
            acct = _c.execute("SELECT portfolio_value FROM accounts WHERE id=?",
                              (account_id,)).fetchone()
            settings = _c.execute(
                "SELECT risk_pct_per_trade FROM strategy_settings WHERE account_id=? AND strategy=?",
                (account_id, strategy)).fetchone()
            _c.close()
            if acct and acct[0]:
                _risk_pct = (settings[0] if settings and settings[0] else 0.05)
                _n, _b = _rc.capped_contracts(c["max_loss"] * 100, portfolio_value=acct[0],
                                              risk_pct=_risk_pct, ceiling=20)
                suggested = max(_n, 1)
        except Exception:
            pass

        t.add_row(
            rank_str,
            c["expiration"][5:],
            str(c["dte"]),
            f"${c['long_put']:.0f}",
            f"${c['short_put']:.0f}",
            f"${c['short_call']:.0f}",
            f"${c['long_call']:.0f}",
            f"${max(c['put_width'],c['call_width']):.0f}",
            f"[green]${c['total_credit']:.2f}[/green]",
            f"[red]${c['max_loss']:.2f}[/red]",
            f"[{cw_color}]{c['cw_pct']:.0f}%[/{cw_color}]",
            f"[{rr_color}]{c['rr_ratio']:.2f}[/{rr_color}]",
            f"{c['put_delta']:.3f}",
            f"{c['call_delta']:.3f}",
            f"{c['score']:.0f}",
            f"[bold]{suggested}[/bold]",
        )

    console.print(f"[bold]Top {len(condors)} iron condors — {ticker}[/bold]")
    console.print()
    console.print(t)
    console.print()

    best = condors[0]
    suggested_best = 1
    _best_binding = None
    _best_note = None
    try:
        from helm.db import get_conn as _gc2
        from helm import risk_cap as _rc2
        _c2 = _gc2()
        acct2 = _c2.execute("SELECT portfolio_value FROM accounts WHERE id=?",
                            (account_id,)).fetchone()
        settings2 = _c2.execute(
            "SELECT risk_pct_per_trade FROM strategy_settings WHERE account_id=? AND strategy=?",
            (account_id, strategy)).fetchone()
        _c2.close()
        if acct2 and acct2[0]:
            _risk_pct2 = (settings2[0] if settings2 and settings2[0] else 0.05)
            _n2, _best_binding = _rc2.capped_contracts(
                best["max_loss"] * 100, portfolio_value=acct2[0],
                risk_pct=_risk_pct2, ceiling=20)
            # Still floors to 1 (W201 did not decide condors) -- but says so.
            suggested_best, _best_binding, _best_note = _rc2.size_decision(
                strategy, _n2, _best_binding, best["max_loss"] * 100)
    except Exception:
        pass

    total_credit = round(best["total_credit"] * 100 * suggested_best, 0)
    total_risk   = round(best["max_loss"] * 100 * suggested_best, 0)
    put_be = round(best["short_put"] - best["total_credit"], 2)
    call_be = round(best["short_call"] + best["total_credit"], 2)

    _cap_note = f" ({_best_note})" if _best_note else ""
    console.print(Panel(
        f"[bold green]Top pick:[/bold green] {ticker} Iron Condor "
        f"{best['expiration']} ({best['dte']}d)\n\n"
        f"  [dim]─── Put Spread ───[/dim]\n"
        f"  Long  PUT  ${best['long_put']:.0f}  |  "
        f"Short PUT  ${best['short_put']:.0f}  →  Credit ${best['put_credit']:.2f}  (Δ {best['put_delta']:.3f})\n\n"
        f"  [dim]─── Call Spread ───[/dim]\n"
        f"  Short CALL ${best['short_call']:.0f}  |  "
        f"Long  CALL ${best['long_call']:.0f}  →  Credit ${best['call_credit']:.2f}  (Δ {best['call_delta']:.3f})\n\n"
        f"  Total credit: [green]${best['total_credit']:.2f}/contract[/green]  |  "
        f"Max loss: [red]${best['max_loss']:.2f}/contract[/red]\n"
        f"  Credit/width: {best['cw_pct']:.0f}%  |  R/R: {best['rr_ratio']:.2f}\n"
        f"  Break-evens: ${put_be:.2f} (put) / ${call_be:.2f} (call)\n\n"
        f"  Suggested: [bold]{suggested_best} contract(s)[/bold]{_cap_note}  |  "
        f"Collect: [green]${total_credit:.0f}[/green]  |  "
        f"Max risk: [red]${total_risk:.0f}[/red]\n\n"
        f"[dim]To open: [bold]helm open {ticker} IRON_CONDOR --confirm[/bold][/dim]",
        title="Recommendation",
        border_style="green"
    ))
    console.print()

    # --confirm flow for iron condors (HELM-013)
    if "--confirm" in args:
        # W7 (s86): the condor confirm still selects by rank. Rather than accept
        # a pin and quietly ignore it -- which would read as "this exact
        # structure" while behaving exactly as before -- refuse. Silently
        # ignoring a safety argument is the worse failure of the two.
        # HELM-153 (s99): read the pin from `args`, which this function is
        # actually given. This tested `pin_strike`, a name never passed in,
        # so the refusal path RAISED NameError instead of refusing -- before
        # any prompt and before any write. Every condor `--confirm` has
        # crashed this way since s86; the intent below was always right, the
        # variable was not. Same behaviour: a pinned condor is refused, an
        # unpinned one goes on to the prompts.
        if "--strike" in args or "--expiry" in args:
            console.print("[red]--strike/--expiry are not wired for iron "
                          "condors.[/red]")
            console.print("[dim]A condor is four legs; one strike does not name "
                          "it. Refusing rather than selecting by rank while "
                          "looking like a pin. Open it interactively.[/dim]")
            console.print()
            return
        confirm_condor(ticker, strategy, condors, config, spot, args)


def evaluate_strangles(ticker: str, strategy: str, config: dict,
                       dte_target: int = None, top_n: int = 6) -> list:
    """
    Evaluate iron condor contracts.
    Finds best OTM put + OTM call pair for the same expiration.
    Returns list of strangle dicts sorted by score.
    """
    import yfinance as yf
    import math

    # HELM-135 (W71): the same resolved band as evaluate_contracts uses.
    # Applied to EVERY sell-side evaluator, not just the single-leg one --
    # a fix that lands on one path and not its siblings is exactly what
    # produced the condor loss documented above.
    from helm.entry_bands import effective_bands as _eff_bands
    _bands, _band_notes = _eff_bands(strategy, config)
    delta_min = _bands["delta_min"]
    delta_max = _bands["delta_max"]
    delta_sweet = config["delta_sweet"]
    dte_min = _bands["dte_min"]
    dte_max = _bands["dte_max"]

    if dte_target:
        dte_min = max(7, dte_target - 7)
        dte_max = dte_target + 7
    # HELM-106: a targeted DTE may not undercut the management line either
    dte_min = _entry_dte_floor(strategy, dte_min)

    tk = yf.Ticker(ticker)
    info = tk.fast_info
    spot = getattr(info, "last_price", None)
    if not spot:
        hist = tk.history(period="5d")
        spot = float(hist["Close"].iloc[-1]) if not hist.empty else None
    if not spot:
        raise ValueError(f"Cannot fetch price for {ticker}")

    today = __import__("datetime").date.today()
    expirations = tk.options
    target_exps = []
    for exp in expirations:
        d = (__import__("datetime").datetime.strptime(exp, "%Y-%m-%d").date() - today).days
        if dte_min <= d <= dte_max:
            target_exps.append((exp, d))

    if not target_exps:
        raise ValueError(f"No expiries in {dte_min}-{dte_max} DTE range")

    strangles = []

    for exp, days in target_exps:
        try:
            chain = tk.option_chain(exp)
            puts  = chain.puts
            calls = chain.calls

            def get_candidates(df, opt_type):
                candidates = []
                for _, row in df.iterrows():
                    strike = float(row["strike"])
                    bid = row.get("bid", 0) or 0
                    ask = row.get("ask", 0) or 0
                    if float(bid) <= 0 or float(ask) <= 0:
                        continue
                    oi = oi_int(row.get("openInterest"))
                    if oi < 500:
                        continue
                    mid = (float(bid) + float(ask)) / 2
                    iv  = row.get("impliedVolatility", None)

                    # Compute delta
                    delta = None
                    if iv and float(iv) > 0:
                        try:
                            iv_val = float(iv)
                            T = days / 365.0
                            S, K, r = spot, strike, 0.045
                            d1 = (math.log(S/K) + (r + 0.5*iv_val**2)*T) / (iv_val*math.sqrt(T))
                            from scipy.stats import norm
                            if opt_type == "PUT":
                                delta = abs(norm.cdf(d1) - 1)
                            else:
                                delta = norm.cdf(d1)
                        except Exception:
                            pass

                    if delta is None or not (delta_min <= delta <= delta_max):
                        continue

                    # For puts: strike must be below spot; for calls: above spot
                    if opt_type == "PUT" and strike >= spot:
                        continue
                    if opt_type == "CALL" and strike <= spot:
                        continue

                    candidates.append({
                        "strike": strike,
                        "bid": round(float(bid), 2),
                        "ask": round(float(ask), 2),
                        "mid": round(mid, 2),
                        "iv": round(float(iv)*100, 1) if iv else None,
                        "oi": oi,
                        "delta": round(delta, 3),
                        "opt_type": opt_type,
                    })
                return candidates

            put_candidates  = get_candidates(puts, "PUT")
            call_candidates = get_candidates(calls, "CALL")

            if not put_candidates or not call_candidates:
                continue

            # Pair best put with best call (closest to delta sweet spot)
            d_lo, d_hi = delta_sweet
            d_mid = (d_lo + d_hi) / 2

            def delta_score(c):
                return abs(c["delta"] - d_mid)

            put_candidates.sort(key=delta_score)
            call_candidates.sort(key=delta_score)

            # Evaluate top 3 puts x top 3 calls
            for put in put_candidates[:3]:
                for call in call_candidates[:3]:
                    net_credit = round(put["mid"] + call["mid"], 2)
                    put_pct    = round((put["ask"]-put["bid"])/put["mid"]*100, 1) if put["mid"] > 0 else None
                    call_pct   = round((call["ask"]-call["bid"])/call["mid"]*100, 1) if call["mid"] > 0 else None

                    # Width between strikes (max loss zone)
                    width = round(call["strike"] - put["strike"], 2)

                    # Score
                    score = 0.0
                    for leg in [put, call]:
                        if d_lo <= leg["delta"] <= d_hi: score += 20
                        elif (d_lo-0.05) <= leg["delta"] <= (d_hi+0.05): score += 10
                        if leg["oi"] >= 1000: score += 10
                        elif leg["oi"] >= 500: score += 5
                    if put_pct and put_pct <= 5: score += 10
                    if call_pct and call_pct <= 5: score += 10
                    if net_credit >= 2.0: score += 10
                    elif net_credit >= 1.0: score += 5

                    strangles.append({
                        "ticker": ticker,
                        "strategy": strategy,
                        "expiration": exp,
                        "dte": days,
                        "put_strike": put["strike"],
                        "call_strike": call["strike"],
                        "width": width,
                        "put_bid": put["bid"],
                        "put_ask": put["ask"],
                        "put_mid": put["mid"],
                        "put_delta": put["delta"],
                        "put_iv": put["iv"],
                        "put_oi": put["oi"],
                        "call_bid": call["bid"],
                        "call_ask": call["ask"],
                        "call_mid": call["mid"],
                        "call_delta": call["delta"],
                        "call_iv": call["iv"],
                        "call_oi": call["oi"],
                        "net_credit": net_credit,
                        "score": round(score, 1),
                    })

        except Exception:
            continue

    # Deduplicate and sort
    seen = set()
    unique = []
    for s in sorted(strangles, key=lambda x: -x["score"]):
        key = (s["expiration"], s["put_strike"], s["call_strike"])
        if key not in seen:
            seen.add(key)
            unique.append(s)

    return unique[:top_n]


def display_strangles(ticker: str, strategy: str, config: dict, strangles: list,
                      spot: float, atr: float, account_id: str, args: list):
    """Display iron condor evaluation results."""

    console.print()
    if spot:
        atr_str = f"  ATR(14): ${atr:.2f}  →  1-ATR put: ${spot-atr:.2f}  1-ATR call: ${spot+atr:.2f}" if atr else ""
        console.print(f"  Spot: [bold]${spot:.2f}[/bold]{atr_str}")
        console.print()

    t = Table(box=box.SIMPLE_HEAD, show_header=True, padding=(0,1), width=180)
    t.add_column("Rank",      width=5,  no_wrap=True)
    t.add_column("Exp",       width=6,  no_wrap=True)
    t.add_column("DTE",       justify="right", width=4)
    t.add_column("Put Strike", justify="right", width=10)
    t.add_column("Call Strike", justify="right", width=11)
    t.add_column("Width",     justify="right", width=7)
    t.add_column("Put Mid",   justify="right", width=8)
    t.add_column("Call Mid",  justify="right", width=9)
    t.add_column("Credit",    justify="right", width=8)
    t.add_column("Put Δ",     justify="right", width=7)
    t.add_column("Call Δ",    justify="right", width=7)
    t.add_column("Put IV",    justify="right", width=7)
    t.add_column("Put OI",    justify="right", width=8)
    t.add_column("Score",     justify="right", width=6)
    t.add_column("Contracts", justify="right", width=10)

    for rank, s in enumerate(strangles, 1):
        rank_str = "[green]#1[/green]" if rank==1 else "[cyan]#2[/cyan]" if rank==2 else f"#{rank}"

        # Sizing: max loss is theoretically unlimited but use width as proxy
        suggested = 1
        try:
            from helm.db import get_conn as _gc
            _c = _gc()
            acct = _c.execute("SELECT portfolio_value FROM accounts WHERE id=?",
                              (account_id,)).fetchone()
            _c.close()
            if acct and acct[0]:
                max_risk = acct[0] * 0.05
                # Use 2x width as proxy for max loss per contract
                loss_proxy = s["width"] * 2 * 100
                suggested = max(1, min(20, int(max_risk / loss_proxy)))
        except Exception:
            pass

        t.add_row(
            rank_str,
            s["expiration"][5:],
            str(s["dte"]),
            f"${s['put_strike']:.0f}",
            f"${s['call_strike']:.0f}",
            f"${s['width']:.0f}",
            f"${s['put_mid']:.2f}",
            f"${s['call_mid']:.2f}",
            f"[green]${s['net_credit']:.2f}[/green]",
            f"{s['put_delta']:.3f}",
            f"{s['call_delta']:.3f}",
            f"{s['put_iv']:.0f}%" if s.get("put_iv") else "--",
            f"{s['put_oi']:,}",
            f"{s['score']:.0f}",
            f"[bold]{suggested}[/bold]",
        )

    console.print(f"[bold]Top {len(strangles)} strangles — {ticker} Iron Condor[/bold]")
    console.print()
    console.print(t)
    console.print()

    # Best strangle summary
    best = strangles[0]
    suggested_best = 1
    try:
        from helm.db import get_conn as _gc2
        _c2 = _gc2()
        acct2 = _c2.execute("SELECT portfolio_value FROM accounts WHERE id=?",
                            (account_id,)).fetchone()
        _c2.close()
        if acct2 and acct2[0]:
            loss_proxy = best["width"] * 2 * 100
            suggested_best = max(1, min(20, int((acct2[0] * 0.05) / loss_proxy)))
    except Exception:
        pass

    total_credit = round(best["net_credit"] * 100 * suggested_best, 0)

    console.print(Panel(
        f"[bold green]Top pick:[/bold green] {ticker} Iron Condor "
        f"{best['expiration']} ({best['dte']}d)\n"
        f"  Sell PUT  ${best['put_strike']:.0f} @ ${best['put_mid']:.2f}  "
        f"(Δ {best['put_delta']:.3f})\n"
        f"  Sell CALL ${best['call_strike']:.0f} @ ${best['call_mid']:.2f}  "
        f"(Δ {best['call_delta']:.3f})\n"
        f"  Net credit: [green]${best['net_credit']:.2f}/contract[/green]  |  "
        f"Width: ${best['width']:.0f}  |  "
        f"Break-evens: ${best['put_strike']-best['net_credit']:.2f} / "
        f"${best['call_strike']+best['net_credit']:.2f}\n\n"
        f"  Suggested: [bold]{suggested_best} contract(s)[/bold]  |  "
        f"Collect: [green]${total_credit:.0f}[/green]\n\n"
        f"[dim]To open: [bold]helm open {ticker} IRON_CONDOR --confirm[/bold][/dim]",
        title="Recommendation",
        border_style="green"
    ))
    console.print()


def evaluate_spreads(ticker: str, strategy: str, config: dict,
                     dte_target: int = None, top_n: int = 6) -> list:
    """
    Evaluate two-leg spread contracts (Bull Put Spread or Bear Call Spread).
    For each short leg candidate, pairs with multiple long leg widths.
    Returns list of spread dicts sorted by score.
    """
    import yfinance as yf
    import math

    opt_type = config["option_type"]
    direction = config["direction"]  # SHORT = selling the spread
    # HELM-135 (W71): the same resolved band as evaluate_contracts uses.
    # Applied to EVERY sell-side evaluator, not just the single-leg one --
    # a fix that lands on one path and not its siblings is exactly what
    # produced the condor loss documented above.
    from helm.entry_bands import effective_bands as _eff_bands
    _bands, _band_notes = _eff_bands(strategy, config)
    delta_min = _bands["delta_min"]
    delta_max = _bands["delta_max"]
    delta_sweet = config["delta_sweet"]
    dte_min = _bands["dte_min"]
    dte_max = _bands["dte_max"]
    spread_widths = config.get("spread_widths", [10, 20])

    if dte_target:
        dte_min = max(7, dte_target - 7)
        dte_max = dte_target + 7
    # HELM-106: a targeted DTE may not undercut the management line either
    dte_min = _entry_dte_floor(strategy, dte_min)

    tk = yf.Ticker(ticker)
    info = tk.fast_info
    spot = getattr(info, "last_price", None)
    if not spot:
        hist = tk.history(period="5d")
        spot = float(hist["Close"].iloc[-1]) if not hist.empty else None
    if not spot:
        raise ValueError(f"Cannot fetch price for {ticker}")

    today = __import__("datetime").date.today()
    expirations = tk.options
    target_exps = []
    for exp in expirations:
        d = (__import__("datetime").datetime.strptime(exp, "%Y-%m-%d").date() - today).days
        if dte_min <= d <= dte_max:
            target_exps.append((exp, d))

    if not target_exps:
        raise ValueError(f"No expiries in {dte_min}-{dte_max} DTE range")

    spreads = []
    for exp, days in target_exps:
        try:
            chain = tk.option_chain(exp)
            df = chain.puts if opt_type == "PUT" else chain.calls

            # Build strike -> row lookup
            strike_data = {}
            for _, row in df.iterrows():
                s = float(row["strike"])
                bid = row.get("bid", 0) or 0
                ask = row.get("ask", 0) or 0
                if bid > 0 and ask > 0:
                    mid = (float(bid) + float(ask)) / 2
                    iv = row.get("impliedVolatility", None)
                    oi = oi_int(row.get("openInterest"))
                    strike_data[s] = {
                        "bid": round(float(bid), 2),
                        "ask": round(float(ask), 2),
                        "mid": round(mid, 2),
                        "iv": round(float(iv)*100, 1) if iv else None,
                        "oi": oi,
                    }

            # Find short leg candidates in delta range
            for _, row in df.iterrows():
                strike = float(row["strike"])
                bid = row.get("bid", 0) or 0
                ask = row.get("ask", 0) or 0
                if bid <= 0 or ask <= 0:
                    continue
                oi = oi_int(row.get("openInterest"))
                if oi < 500:
                    continue

                mid_short = (float(bid) + float(ask)) / 2
                iv = row.get("impliedVolatility", None)

                # Compute delta via BS
                delta = None
                if iv and float(iv) > 0:
                    try:
                        iv_val = float(iv)
                        T = days / 365.0
                        S, K, r = spot, strike, 0.045
                        d1 = (math.log(S/K) + (r + 0.5*iv_val**2)*T) / (iv_val*math.sqrt(T))
                        from scipy.stats import norm
                        delta = abs(norm.cdf(d1) - 1) if opt_type == "PUT" else norm.cdf(d1)
                    except Exception:
                        pass

                if delta is None or not (delta_min <= delta <= delta_max):
                    continue

                # For each spread width, find the long leg
                for width in spread_widths:
                    if opt_type == "PUT":
                        long_strike = round(strike - width, 0)
                    else:
                        long_strike = round(strike + width, 0)

                    if long_strike not in strike_data:
                        # Try nearest available
                        available = sorted(strike_data.keys())
                        if opt_type == "PUT":
                            candidates = [s for s in available if s < strike]
                            long_strike = min(candidates, key=lambda s: abs(s-(strike-width))) if candidates else None
                        else:
                            candidates = [s for s in available if s > strike]
                            long_strike = min(candidates, key=lambda s: abs(s-(strike+width))) if candidates else None

                    if long_strike is None or long_strike not in strike_data:
                        continue

                    long_data = strike_data[long_strike]
                    mid_long = long_data["mid"]

                    net_credit = round(mid_short - mid_long, 2)
                    if net_credit <= 0:
                        continue

                    actual_width = abs(strike - long_strike)
                    max_loss = round(actual_width - net_credit, 2)
                    max_gain = net_credit
                    if max_loss <= 0:
                        continue

                    rr_ratio = round(max_gain / max_loss, 2)
                    credit_to_width = round(net_credit / actual_width * 100, 1)

                    spread_pct_short = round((float(ask)-float(bid)) / mid_short * 100, 1) if mid_short > 0 else None
                    spread_pct_long = round((long_data["ask"]-long_data["bid"]) / mid_long * 100, 1) if mid_long > 0 else None

                    # Score: favor good R/R, tight spreads, adequate OI
                    if credit_to_width < 20: continue  # min 20% credit/width
                    score = 0.0
                    d_lo, d_hi = delta_sweet
                    if d_lo <= delta <= d_hi: score += 30
                    elif (d_lo-0.10) <= delta <= (d_hi+0.10): score += 15
                    if credit_to_width >= 30: score += 25
                    elif credit_to_width >= 20: score += 18
                    elif credit_to_width >= 15: score += 10
                    if oi >= 1000: score += 15
                    elif oi >= 500: score += 10
                    elif oi >= 100: score += 5
                    if spread_pct_short and spread_pct_short <= 5: score += 15
                    elif spread_pct_short and spread_pct_short <= 10: score += 8
                    if rr_ratio >= 0.50: score += 15
                    elif rr_ratio >= 0.33: score += 8

                    spreads.append({
                        "ticker": ticker,
                        "strategy": strategy,
                        "expiration": exp,
                        "dte": days,
                        "short_strike": strike,
                        "long_strike": long_strike,
                        "width": actual_width,
                        "opt_type": opt_type,
                        "short_bid": float(bid),
                        "short_ask": float(ask),
                        "short_mid": round(mid_short, 2),
                        "long_bid": long_data["bid"],
                        "long_ask": long_data["ask"],
                        "long_mid": mid_long,
                        "net_credit": net_credit,
                        "max_loss": max_loss,
                        "max_gain": max_gain,
                        "rr_ratio": rr_ratio,
                        "credit_to_width_pct": credit_to_width,
                        "delta": round(delta, 3),
                        "iv": round(float(iv)*100, 1) if iv else None,
                        "oi": oi,
                        "spread_pct": spread_pct_short,
                        "score": round(score, 1),
                    })

        except Exception:
            continue

    spreads.sort(key=lambda s: -s["score"])
    return spreads[:top_n]



def evaluate_straddles(ticker, strategy, config, dte_target=None, top_n=5):
    import yfinance as yf
    from datetime import date, datetime
    tk = yf.Ticker(ticker)
    spot = tk.fast_info.get('last_price') or tk.fast_info.get('previous_close', 0)
    if not spot: return []
    dte_min = config.get('dte_min', 30)
    dte_min = _entry_dte_floor(strategy, dte_min)  # HELM-106 entry-runway invariant
    dte_max = config.get('dte_max', 90)
    dte_sweet = config.get('dte_sweet', 45)
    today = date.today()
    results = []
    for exp in tk.options:
        d = datetime.strptime(exp, '%Y-%m-%d').date()
        dte = (d - today).days
        if not (dte_min <= dte <= dte_max): continue
        if dte_target and abs(dte - dte_target) > 10: continue
        try:
            chain = tk.option_chain(exp)
        except Exception:
            continue
        calls = chain.calls[chain.calls['bid'] > 0].copy()
        puts  = chain.puts[chain.puts['bid'] > 0].copy()
        if calls.empty or puts.empty: continue
        calls['spot_dist'] = abs(calls['strike'] - spot)
        for _, call_row in calls.nsmallest(3, 'spot_dist').iterrows():
            strike = call_row['strike']
            pm = puts[puts['strike'] == strike]
            if pm.empty: continue
            put_row = pm.iloc[0]
            call_mid = (call_row['bid'] + call_row['ask']) / 2
            put_mid  = (put_row['bid']  + put_row['ask'])  / 2
            total_debit = round(call_mid + put_mid, 2)
            call_oi = int(call_row.get('openInterest', 0) or 0)
            put_oi  = int(put_row.get('openInterest', 0)  or 0)
            if min(call_oi, put_oi) < 500: continue
            call_sp = (call_row['ask'] - call_row['bid']) / call_mid * 100 if call_mid > 0 else 99
            put_sp  = (put_row['ask']  - put_row['bid'])  / put_mid  * 100 if put_mid  > 0 else 99
            if max(call_sp, put_sp) > 25: continue
            score = 50.0 - abs(strike - spot) / spot * 50
            score += max(0, 10 - max(call_sp, put_sp)) - abs(dte - dte_sweet) * 0.2
            score += min(10, min(call_oi, put_oi) / 500)
            results.append({'exp': exp, 'dte': dte, 'strike': strike,
                'call_mid': call_mid, 'put_mid': put_mid, 'total_debit': total_debit,
                'call_ask': round(float(call_row['ask']), 2), 'put_ask': round(float(put_row['ask']), 2),
                'call_oi': call_oi, 'put_oi': put_oi,
                'be_down': round(strike - total_debit, 2),
                'be_up':   round(strike + total_debit, 2),
                'pct_move_needed': round(total_debit / spot * 100, 1),
                'score': round(score, 1)})
    return sorted(results, key=lambda x: -x['score'])[:top_n]

def display_straddles(ticker, strategy, config, straddles, spot, atr, account_id, args):
    from rich.table import Table
    from rich import box as _box
    console.print()
    console.print(Panel.fit(
        f'[bold]HELM Open -- {ticker} Long Straddle[/bold]\n'
        f'[dim]Buy ATM call + put | DTE {config["dte_min"]}-{config["dte_max"]} | Data: IBKR live[/dim]',
        border_style='cyan'))
    console.print()
    try:
        from helm.models.iv_history import IVHistory
        ivr_data = IVHistory.for_tickers([ticker]).get(ticker, {})
        ivr_val = ivr_data.get('iv_rank') if ivr_data else None
        if ivr_val is not None:
            if ivr_val > 40:
                console.print(f'  [yellow]Warning IVR {ivr_val:.0f} -- elevated. Best at IVR < 35.[/yellow]')
            else:
                console.print(f'  [green]IVR {ivr_val:.0f} -- cheap. Good straddle entry.[/green]')
            console.print()
    except Exception:
        pass
    if atr:
        console.print(f'  Spot: ${spot:,.2f}  ATR(14): ${atr:.2f}')
        console.print()
    tbl = Table(box=_box.SIMPLE, show_header=True, header_style='bold dim')
    for col, w in [('Rank',5),('Exp',10),('DTE',5),('Strike',8),('Call Mid',9),('Put Mid',9),('Total Cost',11),('Min OI',8),('Break-evens',22),('Move Needed',12),('Score',7)]:
        tbl.add_column(col, justify='right' if col not in ('Rank','Exp','Break-evens') else 'left', width=w)
    for i, s in enumerate(straddles, 1):
        tbl.add_row(f'#{i}', s['exp'], str(s['dte']), f'${s["strike"]:.1f}',
            f'${s["call_mid"]:.2f}', f'${s["put_mid"]:.2f}', f'${s["total_debit"]:.2f}',
            f'{min(s["call_oi"],s["put_oi"]):,}', f'${s["be_down"]:.2f} / ${s["be_up"]:.2f}',
            f'{s["pct_move_needed"]:.1f}%', str(s['score']))
    console.print(f'Top {len(straddles)} straddles -- {ticker} Long Straddle')
    console.print()
    console.print(tbl)
    console.print()
    best = straddles[0]
    contracts, _binding, _note = suggest_contracts(
        strategy, best['strike'], best['total_debit'], account_id, ticker=ticker)
    # W160 has no decided risk formula for LONG_STRADDLE (two long legs,
    # not enumerated in s122's decision) -- sized on the pre-W160 cash
    # ceiling only, same as before this change.
    total_cost = round(best['total_debit'] * contracts * 100, 2)
    console.print(Panel(
        f'[bold green]Top pick:[/bold green] {ticker} Straddle ${best["strike"]:.1f} {best["exp"]} ({best["dte"]}d)\n'
        f'  Buy CALL ${best["strike"]:.1f} @ ${best["call_mid"]:.2f}  |  Buy PUT ${best["strike"]:.1f} @ ${best["put_mid"]:.2f}\n'
        f'  Total debit: ${best["total_debit"]:.2f}/contract  |  Break-evens: ${best["be_down"]:.2f} / ${best["be_up"]:.2f}\n'
        f'  Move needed: {best["pct_move_needed"]:.1f}% in either direction\n\n'
        f'  Suggested: {contracts} contract(s)  |  Total cost: ${total_cost:,.0f}\n\n'
        f'[dim]To open: [bold]helm open {ticker} LONG_STRADDLE --confirm[/bold][/dim]',
        title='Recommendation', border_style='green'))
    console.print()



def evaluate_diagonals(ticker: str, strategy: str, config: dict,
                       dte_target: int = None, top_n: int = 6,
                       side: str = "CALL", trace: dict = None) -> list:
    """
    Evaluate CALL diagonals (DIAGONAL, PMCC): long deeper-ITM back-month call +
    short nearer-term higher-strike call, legs at DIFFERENT expiries. Delta-
    selected via a Black-Scholes delta from yfinance IV (chains carry no greeks).
    Silent (no console) for the paper-generate path; robust weekend-spot
    fallback. Returns a ranked list of flat dicts; the booker consumes ranked[0].
    max_profit is intentionally NOT computed -- a diagonal's upside is path-
    dependent because the legs don't co-expire.
    """
    import yfinance as yf
    import math
    from datetime import date, datetime
    from scipy.stats import norm

    s_dte_min, s_dte_max, s_dte_sweet = config["short_dte_min"], config["short_dte_max"], config["short_dte_sweet"]
    s_dmin, s_dmax, s_dsweet = config["short_delta_min"], config["short_delta_max"], config["short_delta_sweet"]
    l_dte_min, l_dte_max, l_dte_sweet = config["long_dte_min"], config["long_dte_max"], config["long_dte_sweet"]
    l_dmin, l_dmax, l_dsweet = config["long_delta_min"], config["long_delta_max"], config["long_delta_sweet"]
    max_debit_pct = config.get("max_debit_pct", 0.75)
    is_put = (str(side).upper() == "PUT")

    # W146 (s108): five gates can empty this function and it used to return a
    # bare [] from any of them, so the CLI's "No diagonal combinations found
    # matching risk criteria" named a verdict without naming the gate that
    # reached it. Attributing ONE name (LIN) took a purpose-built probe. Pass a
    # dict as trace and it comes back filled; callers that pass nothing are
    # unchanged. Counting only -- no gate moves.
    _t = trace if trace is not None else {}
    _t.update({"stopped_at": None, "short_exps": 0, "long_exps": 0,
               "short_rows": 0, "short_pass_oi": 0, "short_pass_delta": 0,
               "long_rows": 0, "long_pass_strike": 0, "long_pass_oi": 0,
               "long_pass_delta": 0, "dropped_no_long": 0,
               "dropped_net_debit": 0, "dropped_debit_ratio": 0})

    # HELM-109 (s85, Russ): the entry-runway invariant (HELM-106) applies here
    # too. This was the one evaluate_* that never called _entry_dte_floor, so a
    # diagonal could open inside its own management window. It binds on the
    # SHORT leg -- that is the leg carrying the exit threshold; the long back
    # leg is structural and is not managed to a DTE line.
    #
    # Sequencing matters: DIAGONAL/DIAGONAL_PUT carried dte_exit_threshold = 30,
    # which would have floored entry at 37 against a 21-45 short window and
    # quietly reshaped the strategy. The threshold was re-based to 21 first
    # (s85, matching PMCC), so the floor lands at 28 and the sweet spot at 30
    # still routes. A front leg designed to live 21-45 days and be managed by
    # rolling should not carry an exit gate that fires before it is halfway
    # through its intended life.
    #
    # Still unwired here (HELM-109 tail): dte_target is ignored by this
    # function, so `helm open X DIAGONAL --dte N` does not retarget the legs.
    s_dte_min = _entry_dte_floor(strategy, s_dte_min)
    # W146: the trace carries the FLOORED window, not the config's. Reporting
    # the raw 21 in a miss message would be the same defect W147 just fixed in
    # the panel header -- a surface naming a number the code does not use.
    _t["short_dte_min_eff"], _t["short_dte_max_eff"] = s_dte_min, s_dte_max
    _t["long_dte_min_eff"], _t["long_dte_max_eff"] = l_dte_min, l_dte_max

    tk = yf.Ticker(ticker)
    spot = getattr(tk.fast_info, "last_price", None)
    if not spot:
        hist = tk.history(period="5d")
        spot = float(hist["Close"].iloc[-1]) if not hist.empty else None
    if not spot:
        _t["stopped_at"] = "spot"
        return []

    def bs_delta(strike, iv_pct, dte_days):
        try:
            iv = (iv_pct or 0) / 100.0
            if iv <= 0 or dte_days <= 0 or strike <= 0:
                return None
            T = dte_days / 365.0
            d1 = (math.log(spot / strike) + (0.045 + 0.5 * iv**2) * T) / (iv * math.sqrt(T))
            # delta MAGNITUDE in [0,1]: call N(d1); put 1-N(d1)=N(-d1)
            return float(norm.cdf(-d1) if is_put else norm.cdf(d1))
        except Exception:
            return None

    def sweet_mid(s):
        return (s[0] + s[1]) / 2 if isinstance(s, (tuple, list)) else s

    today = date.today()
    short_exps, long_exps = [], []
    for exp in tk.options:
        try:
            d = (datetime.strptime(exp, "%Y-%m-%d").date() - today).days
        except Exception:
            continue
        if s_dte_min <= d <= s_dte_max:
            short_exps.append((d, exp))
        elif l_dte_min <= d <= l_dte_max:
            long_exps.append((d, exp))
    _t["short_exps"], _t["long_exps"] = len(short_exps), len(long_exps)
    if not short_exps or not long_exps:
        _t["stopped_at"] = "expiries"
        return []
    short_exps.sort(key=lambda x: abs(x[0] - s_dte_sweet))
    long_exps.sort(key=lambda x: abs(x[0] - l_dte_sweet))

    def opt_rows(exp):
        try:
            df = tk.option_chain(exp).puts if is_put else tk.option_chain(exp).calls
        except Exception:
            return []
        out = []
        for _, r in df.iterrows():
            bid = float(r.get("bid", 0) or 0); ask = float(r.get("ask", 0) or 0)
            if bid <= 0 or ask <= 0:
                continue
            mid = round((bid + ask) / 2, 2)
            out.append({"strike": float(r["strike"]), "bid": round(bid, 2), "ask": round(ask, 2),
                        "mid": mid, "iv": round(float(r.get("impliedVolatility", 0) or 0) * 100, 1),
                        "oi": oi_int(r.get("openInterest")),
                        "spread_pct": round((ask - bid) / mid, 3) if mid > 0 else 9.0})
        return out

    short_cands = []
    for dte, exp in short_exps[:3]:
        for c in opt_rows(exp):
            _t["short_rows"] += 1
            if c["oi"] < 100:
                continue
            _t["short_pass_oi"] += 1
            delta = bs_delta(c["strike"], c["iv"], dte)
            if delta is None or not (s_dmin <= delta <= s_dmax):
                continue
            _t["short_pass_delta"] += 1
            short_cands.append({**c, "exp": exp, "dte": dte, "delta": round(delta, 3)})
    if not short_cands:
        _t["stopped_at"] = "short_leg"
        return []
    short_cands.sort(key=lambda x: abs(x["delta"] - sweet_mid(s_dsweet)))

    results = []
    for short in short_cands[:4]:
        best = None
        for dte, exp in long_exps[:3]:
            for c in opt_rows(exp):
                _t["long_rows"] += 1
                bad_strike = (c["strike"] < short["strike"]) if is_put else (c["strike"] > short["strike"])
                # W146: strike and OI split apart so the counters can say which
                # one bit. Both were skips before and both still are -- the
                # order between two continues changes nothing but the tally.
                if bad_strike:
                    continue
                _t["long_pass_strike"] += 1
                if c["oi"] < 100:
                    continue
                _t["long_pass_oi"] += 1
                delta = bs_delta(c["strike"], c["iv"], dte)
                if delta is None or not (l_dmin <= delta <= l_dmax):
                    continue
                _t["long_pass_delta"] += 1
                prox = -abs(delta - sweet_mid(l_dsweet))
                if best is None or prox > best[0]:
                    best = (prox, {**c, "exp": exp, "dte": dte, "delta": round(delta, 3)})
        if best is None:
            _t["dropped_no_long"] += 1
            continue
        long = best[1]

        net_debit = round(long["mid"] - short["mid"], 2)
        if net_debit <= 0:
            _t["dropped_net_debit"] += 1
            continue
        width = round(abs(short["strike"] - long["strike"]), 2)
        if width > 0 and (net_debit / width) > max_debit_pct:
            _t["dropped_debit_ratio"] += 1
            continue
        breakeven = round(short["strike"] + (-net_debit if is_put else net_debit), 2)

        score = 0.0
        if s_dsweet[0] <= short["delta"] <= s_dsweet[1]: score += 20
        elif (s_dsweet[0] - 0.05) <= short["delta"] <= (s_dsweet[1] + 0.05): score += 10
        if l_dsweet[0] <= long["delta"] <= l_dsweet[1]: score += 20
        elif (l_dsweet[0] - 0.05) <= long["delta"] <= (l_dsweet[1] + 0.05): score += 10
        for oi in (short["oi"], long["oi"]):
            if oi >= 1000: score += 8
            elif oi >= 500: score += 4
        score += max(0.0, 10 - 0.5 * short["spread_pct"] * 100)
        score += max(0.0, 10 - 0.5 * long["spread_pct"] * 100)
        score -= abs(short["dte"] - s_dte_sweet) * 0.1
        score -= abs(long["dte"] - l_dte_sweet) * 0.02

        results.append({
            "ticker": ticker, "strategy": strategy,
            "short_exp": short["exp"], "short_dte": short["dte"], "short_strike": short["strike"],
            "short_mid": short["mid"], "short_bid": short["bid"], "short_delta": short["delta"],
            "short_iv": short["iv"], "short_oi": short["oi"],
            "long_exp": long["exp"], "long_dte": long["dte"], "long_strike": long["strike"],
            "long_mid": long["mid"], "long_ask": long["ask"], "long_delta": long["delta"],
            "long_iv": long["iv"], "long_oi": long["oi"],
            "net_debit": net_debit, "width": width, "breakeven": breakeven, "score": round(score, 1),
        })

    if not results:
        # W146: name the gate that emptied it. Ordered by which is the more
        # specific finding, not by which fires first.
        if _t["dropped_debit_ratio"]:
            _t["stopped_at"] = "debit_ratio"
        elif _t["dropped_net_debit"]:
            _t["stopped_at"] = "net_debit"
        else:
            _t["stopped_at"] = "long_leg"

    results.sort(key=lambda x: -x["score"])
    return results[:top_n]


def evaluate_debit_spreads(ticker, strategy, config, dte_target=None, top_n=5):
    import yfinance as yf
    from datetime import date, datetime
    is_bear = strategy == 'BEAR_PUT_SPREAD'
    tk = yf.Ticker(ticker)
    spot = getattr(tk.fast_info, 'last_price', None)
    if not spot:
        hist = tk.history(period='5d')
        spot = float(hist['Close'].iloc[-1]) if not hist.empty else None
    if not spot:
        return []
    dte_min = config.get('dte_min', 30)
    dte_min = _entry_dte_floor(strategy, dte_min)  # HELM-106 entry-runway invariant
    dte_max = config.get('dte_max', 90)
    dte_sweet = config.get('dte_sweet', 60)
    widths = config.get('spread_widths', [5, 10, 15, 20, 25])
    today = date.today()
    results = []
    for exp in tk.options:
        d = datetime.strptime(exp, '%Y-%m-%d').date()
        dte = (d - today).days
        if not (dte_min <= dte <= dte_max): continue
        if dte_target and abs(dte - dte_target) > 10: continue
        try:
            chain = tk.option_chain(exp)
            opts = chain.puts if is_bear else chain.calls
        except Exception:
            continue
        opts = opts[opts['bid'] > 0].copy()
        if opts.empty: continue
        for _, long_row in opts.iterrows():
            long_strike = long_row['strike']
            sp = long_strike / spot
            if is_bear:
                if not (0.88 <= sp <= 1.02): continue
            else:
                if not (0.98 <= sp <= 1.12): continue
            long_mid = (long_row['bid'] + long_row['ask']) / 2
            long_oi = int(long_row.get('openInterest', 0) or 0)
            if long_oi < 500 or long_mid <= 0: continue
            for width in widths:
                short_strike = long_strike - width if is_bear else long_strike + width
                sm = opts[opts['strike'] == short_strike]
                if sm.empty: continue
                short_row = sm.iloc[0]
                short_mid = (short_row['bid'] + short_row['ask']) / 2
                short_oi = int(short_row.get('openInterest', 0) or 0)
                if short_oi < 500 or short_mid <= 0: continue
                net_debit = round(long_mid - short_mid, 2)
                if net_debit <= 0: continue
                max_profit = round(width - net_debit, 2)
                if max_profit <= 0: continue
                dtw = round(net_debit / width * 100, 1)
                rr = round(max_profit / net_debit, 2)
                lsp = (long_row['ask'] - long_row['bid']) / long_mid * 100
                ssp = (short_row['ask'] - short_row['bid']) / short_mid * 100
                if max(lsp, ssp) > 30: continue
                score = 0.0
                if dtw <= 40: score += 20
                elif dtw <= 50: score += 12
                else: score += 5
                if rr >= 1.5: score += 20
                elif rr >= 1.0: score += 12
                if min(long_oi, short_oi) >= 1000: score += 15
                elif min(long_oi, short_oi) >= 500: score += 8
                score -= abs(dte - dte_sweet) * 0.2
                results.append({'exp': exp, 'dte': dte, 'long_strike': long_strike,
                    'short_strike': short_strike, 'width': width, 'long_mid': long_mid,
                    'short_mid': short_mid, 'net_debit': net_debit, 'max_profit': max_profit,
                    'debit_to_width_pct': dtw, 'rr': rr,
                    'long_oi': long_oi, 'short_oi': short_oi,
                    'long_bid': float(long_row['bid']), 'long_ask': float(long_row['ask']),
                    'short_bid': float(short_row['bid']), 'short_ask': float(short_row['ask']),
                    'score': round(score, 1)})
    return sorted(results, key=lambda x: -x['score'])[:top_n]

def display_debit_spreads(ticker, strategy, config, spreads, spot, atr, account_id, args):
    from rich.table import Table
    from rich import box as _box
    is_bear  = strategy == 'BEAR_PUT_SPREAD'
    label    = config.get('label', strategy)
    leg_type = 'PUT' if is_bear else 'CALL'
    console.print()
    console.print(Panel.fit(
        f'[bold]HELM Open -- {ticker} {label}[/bold]\n'
        f'[dim]Debit spread | DTE {config["dte_min"]}-{config["dte_max"]} | Data: IBKR live[/dim]',
        border_style='cyan'))
    console.print()
    if atr:
        s1 = round(spot - atr, 2)
        s2 = round(spot - 2*atr, 2)
        console.print(f'  Spot: ${spot:,.2f}  ATR(14): ${atr:.2f}  -- 1-ATR: ${s1:,.2f}  2-ATR: ${s2:,.2f}')
        console.print()
    tbl = Table(box=_box.SIMPLE, show_header=True, header_style='bold dim')
    for col, w, just in [('Rank',5,'left'),('Exp',10,'left'),('DTE',5,'right'),
        ('Long',8,'right'),('Short',8,'right'),('Width',6,'right'),
        ('Debit',8,'right'),('Max Profit',10,'right'),('D/W%',6,'right'),
        ('R/R',6,'right'),('OI',7,'right'),('Score',7,'right')]:
        tbl.add_column(col, justify=just, width=w)
    for i, s in enumerate(spreads, 1):
        tbl.add_row(f'#{i}', s['exp'], str(s['dte']),
            f'${s["long_strike"]:.0f}', f'${s["short_strike"]:.0f}', f'${s["width"]}',
            f'${s["net_debit"]:.2f}', f'${s["max_profit"]:.2f}',
            f'{s["debit_to_width_pct"]:.0f}%', str(s['rr']),
            f'{min(s["long_oi"],s["short_oi"]):,}', str(s['score']))
    console.print(f'Top {len(spreads)} spreads -- {ticker} {label}')
    console.print()
    console.print(tbl)
    console.print()
    best = spreads[0]
    from helm import risk_cap as _risk_cap
    _risk_per_contract = best['net_debit'] * 100  # a debit spread's max loss IS its debit
    _acct_row = None
    try:
        from helm.db import get_conn as _get_conn
        _c = _get_conn()
        _acct_row = _c.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
        _settings_row = _c.execute(
            "SELECT risk_pct_per_trade FROM strategy_settings WHERE account_id=? AND strategy=?",
            (account_id, strategy)).fetchone()
        _c.close()
    except Exception:
        _settings_row = None
    _portfolio_value = ((_acct_row["portfolio_value"] or _acct_row["buying_power"] or 0)
                        if _acct_row else 0)
    _risk_pct = (_settings_row[0] if _settings_row and _settings_row[0] else 0.05)
    _raw, binding = _risk_cap.capped_contracts(
        _risk_per_contract, portfolio_value=_portfolio_value, risk_pct=_risk_pct, ceiling=20)
    # Still floors to 1 (the one-contract decline covers CSP, long calls and
    # diagonals, not debit spreads) -- and the label says "floored" when it is.
    contracts, binding, _size_note = _risk_cap.size_decision(
        strategy, _raw, binding, _risk_per_contract)
    total_cost = round(best['net_debit'] * contracts * 100, 2)
    console.print(Panel(
        f'[bold green]Top pick:[/bold green] {ticker} {label} '
        f'${best["long_strike"]:.0f}/${best["short_strike"]:.0f} {best["exp"]} ({best["dte"]}d)\n'
        f'  Buy  {leg_type} ${best["long_strike"]:.0f} @ ${best["long_mid"]:.2f}  |  '
        f'Sell {leg_type} ${best["short_strike"]:.0f} @ ${best["short_mid"]:.2f}\n'
        f'  Net debit: ${best["net_debit"]:.2f}/contract  |  '
        f'Max profit: ${best["max_profit"]:.2f}/contract  |  Width: ${best["width"]}\n'
        f'  Debit/width: {best["debit_to_width_pct"]:.0f}%  |  R/R: {best["rr"]}\n\n'
        f'  Suggested: {contracts} contract(s) ({_size_note})  |  '
        f'Total cost: ${total_cost:,.0f}\n\n'
        f'[dim]To open: [bold]helm open {ticker} {strategy} --confirm[/bold][/dim]',
        title='Recommendation', border_style='green'))
    console.print()


# Strategies deliberately off-limits in this IRA (undefined-risk / not IRA-eligible).
# Tokens stay load-bearing for import, check, risk classification & paper code;
# they are refused at the open path only.
OFF_LIMITS = {"SHORT_STRANGLE", "JADE_LIZARD"}


OPEN_BOOKING_RETIRED = True   # s142 (Russ, 2026-10-31): helm open evaluates only; helm fills books


def run():
    args = sys.argv[1:]
    if "--confirm" in args and OPEN_BOOKING_RETIRED and os.environ.get("HELM_OPEN_BOOKING_ON") != "1":
        console.print()
        console.print("[yellow]helm open no longer books trades[/yellow] -- every trade enters HELM from the "
                      "Fidelity download, so a trade is never entered twice.")
        console.print("[dim]Place the trade in Fidelity, download Activity & Orders, then "
                      "[bold]cd ~/Projects/helm && helm fills[/bold] (or \"Update book from Fidelity\" on Today). "
                      "Run helm open without --confirm to evaluate contracts. Nothing was written.[/dim]")
        console.print()
        sys.exit(1)

    if not args or args[0] in ("--help", "-h"):
        console.print()
        console.print("[bold]Usage:[/bold]  helm open <ticker> <strategy> [options]")
        console.print()
        console.print("[dim]Strategies:[/dim]  CSP  COVERED_CALL  LONG_CALL  LONG_PUT  BULL_PUT_SPREAD  BEAR_CALL_SPREAD")
        console.print("[dim]Options:[/dim]")
        console.print("  [cyan]--dte N[/cyan]      Target DTE (default: strategy default)")
        console.print("  [cyan]--top N[/cyan]      Show top N contracts (default: 8)")
        console.print("  [cyan]--max-spread N[/cyan]  Long calls/puts: allow a bid-ask spread up to N% of mid")
        console.print("               this run (default 5); a booking records it in its notes.")
        console.print("  [cyan]--strike S[/cyan]   With --expiry: book THIS contract, not a rank.")
        console.print("               Single-leg: the strike. Spreads: the SHORT strike.")
        console.print("  [cyan]--expiry YYYY-MM-DD[/cyan]  Required alongside --strike.")
        console.print("  [cyan]--long-strike S[/cyan]      Disambiguates two widths sharing a short strike.")
        console.print("  [cyan]--legs SPEC --leg-expiry YYYY-MM-DD[/cyan]  Spreads and condors: book these legs as")
        console.print("               filled, e.g. --legs 115P@2.01,120P@3.02,170C@2.33,175C@1.81")
        console.print("  [dim]The chain is re-pulled at confirm time, so a rank can point at a")
        console.print("   different contract than the one displayed. Naming it refuses rather")
        console.print("   than booking something adjacent.[/dim]")
        console.print()
        return

    if not get_active_account():
        console.print("[red]No active account. Run helm setup first.[/red]")
        return

    # Parse
    dte_target = None
    top_n = 8
    pin_strike = None
    pin_expiry = None
    pin_long = None
    max_spread = None
    positional = []
    i = 0
    while i < len(args):
        if args[i] == "--dte" and i+1 < len(args):   dte_target = int(args[i+1]); i += 2
        elif args[i] == "--top" and i+1 < len(args):  top_n = int(args[i+1]); i += 2
        elif args[i] == "--max-spread" and i+1 < len(args): max_spread = args[i+1]; i += 2
        elif args[i] == "--strike" and i+1 < len(args):      pin_strike = args[i+1]; i += 2
        elif args[i] == "--expiry" and i+1 < len(args):      pin_expiry = args[i+1]; i += 2
        elif args[i] == "--long-strike" and i+1 < len(args): pin_long = args[i+1]; i += 2
        # HELM-152 (W84): what the caller says it is logging. Checked against
        # what is about to be booked, before anything is written.
        elif args[i] == "--expect-contracts" and i+1 < len(args):
            _EXPECT["contracts"] = args[i+1]; i += 2
        elif args[i] == "--expect-fill" and i+1 < len(args):
            _EXPECT["fill"] = args[i+1]; i += 2
        # s126: name a credit vertical's / condor's legs as filled.
        elif args[i] == "--legs" and i+1 < len(args):        _LEGS["spec"] = args[i+1]; i += 2
        elif args[i] == "--leg-expiry" and i+1 < len(args):  _LEGS["expiry"] = args[i+1]; i += 2
        else: positional.append(args[i]); i += 1

    if (_LEGS["spec"] is None) != (_LEGS["expiry"] is None):
        console.print("[red]--legs and --leg-expiry must be given together.[/red]")
        return
    if _LEGS["spec"] is not None and pin_strike is not None:
        console.print("[red]--legs names every leg; do not also pass --strike/--expiry.[/red]")
        return

    # Half a pin is worse than none: it reads as "this exact contract" while
    # still selecting by rank. Refuse rather than silently falling back.
    if (pin_strike is None) != (pin_expiry is None):
        console.print("[red]--strike and --expiry must be given together.[/red]")
        console.print("[dim]Naming half a contract does not name a contract.[/dim]")
        return

    if len(positional) < 2:
        console.print("[red]Specify ticker and strategy.[/red]")
        console.print("[dim]Example: helm open ANET CSP[/dim]")
        return

    ticker   = positional[0].upper()
    strategy = resolve_strategy(positional[1])

    if strategy in OFF_LIMITS:
        console.print(f"[red]Off-limits in this IRA:[/red] {strategy}")
        console.print("[dim]Undefined-risk structure, not IRA-eligible. "
                      "Token kept for import & risk classification only.[/dim]")
        return

    if strategy not in STRATEGY_CONFIG:
        console.print(f"[red]Unknown strategy:[/red] {strategy}")
        console.print(f"[dim]Supported: {', '.join(STRATEGY_CONFIG.keys())}[/dim]")
        return

    # s133: --max-spread N -- this run's buy-side spread limit (long calls/puts only)
    global _LONG_SPREAD_OVERRIDE
    if max_spread is not None:
        if strategy not in LONG_SINGLE_FAMILY:
            console.print("[red]--max-spread applies to LONG_CALL and LONG_PUT only.[/red]")
            return
        try:
            _ms = float(str(max_spread).rstrip("%"))
        except ValueError:
            _ms = None
        if _ms is None or not (0 < _ms <= 50):
            console.print("[red]--max-spread takes a percent of mid between 0 and 50, e.g. --max-spread 8[/red]")
            return
        _LONG_SPREAD_OVERRIDE = _ms
        console.print(f"[yellow]Spread limit this run: {_ms:g}% of mid "
                      f"(default {LONG_SPREAD_PCT_MAX:g}%) -- a booking records it in its notes.[/yellow]")

    config = STRATEGY_CONFIG[strategy]
    account_id = get_active_account()

    # W148 (s108): this label used to report whether IBKR was REACHABLE, not
    # where the numbers below it come from. evaluate_contracts is the only
    # evaluator with an IBKR path -- condors, spreads, strangles, straddles,
    # debit spreads and diagonals are yfinance-only -- so
    # "helm open BX DIAGONAL" printed "Data: IBKR live" above a table built
    # entirely from yfinance. A panel must not claim a source it never read.
    # The flags below are the SAME ones the dispatch further down branches on;
    # a config that sets none of them falls through to evaluate_contracts.
    _not_ibkr = any(config.get(_f) for _f in (
        "is_spread", "is_strangle", "is_condor", "is_diagonal",
        "is_diagonal_put", "is_debit_spread", "is_straddle", "is_pmcc",
        "is_perm"))
    if _not_ibkr:
        data_source = "[dim]yfinance (this strategy's evaluator does not use IBKR)[/dim]"
    else:
        try:
            from helm.ibkr import check_connection as _chk
            from helm.cli.check_cmd import is_market_open as _mkt
            _ibkr_ok = _chk()["connected"]
            _mkt_open = _mkt()
            if _ibkr_ok and _mkt_open:
                data_source = "[green]IBKR live[/green]"
            elif _ibkr_ok:
                data_source = "[yellow]IBKR + yfinance (market closed)[/yellow]"
            else:
                data_source = "[dim]yfinance only[/dim]"
        except Exception:
            data_source = "[dim]yfinance[/dim]"

    # W147 (s108): show the DTE floor that is ENFORCED, not the raw config.
    # HELM-106's entry-runway invariant lifts dte_min on four strategies --
    # CSP, DIAGONAL, DIAGONAL_PUT and PMCC all screen 28, not the 21 their
    # config carries -- and every evaluate_* applies it. The header printed the
    # unfloored number, so the panel advertised a window the code does not use.
    # CSP is the one that matters: it is the most-used route in the system.
    _dte_lo = dte_target or _entry_dte_floor(
        strategy, config.get("dte_min", config.get("short_dte_min", 0)))
    _dte_hi = dte_target or config.get("dte_max", config.get("short_dte_max", 90))
    _dlt_lo = config.get("delta_min", config.get("short_delta_min", 0))
    _dlt_hi = config.get("delta_max", config.get("short_delta_max", 1))

    console.print()
    console.print(Panel.fit(
        f"[bold cyan]HELM Open[/bold cyan] — {ticker} {config['label']}\n"
        f"[dim]Delta {_dlt_lo:.2f}-{_dlt_hi:.2f} | "
        f"DTE {_dte_lo}-{_dte_hi} | "
        f"Spread threshold: 25% | Data: {data_source}[/dim]",
        border_style="cyan"
    ))
    console.print()

    console.print(f"Fetching options chain for [bold]{ticker}[/bold]...")

    # Show IVR context before fetching chain
    from helm.models.iv_history import IVHistory
    _ivr_open = IVHistory.latest(ticker)
    if _ivr_open and _ivr_open.iv_rank is not None:
        ivr_min = config.get("entry_iv_rank_min")
        ivr_max = config.get("entry_iv_rank_max")
        ivr_warn = ""
        if ivr_min and _ivr_open.iv_rank < ivr_min:
            ivr_warn = f"  [yellow]⚠ IVR {_ivr_open.iv_rank:.0f} below strategy min {ivr_min}[/yellow]"
        elif ivr_max and _ivr_open.iv_rank > ivr_max:
            ivr_warn = f"  [yellow]⚠ IVR {_ivr_open.iv_rank:.0f} above strategy max {ivr_max}[/yellow]"
        console.print(f"  IVR: {_ivr_open.rank_label}  IVP: {_ivr_open.percentile_label}  [dim]current IV {_ivr_open.iv_current:.1f}% | 52wk {_ivr_open.iv_52wk_low:.0f}%-{_ivr_open.iv_52wk_high:.0f}%[/dim]{ivr_warn}")

    # HELM-044-L1: per-underlying earnings banner (cache-sourced, no network).
    # Printed in run() before strategy dispatch, so it shows for every helm open.
    # Outside the IVR guard above, so it renders even when IVR data is missing.
    from helm.earnings import earnings_banner_line
    _eb_line = earnings_banner_line(ticker)
    if _eb_line:
        console.print(_eb_line)

    # Get spot price for context
    spot = None
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).fast_info
        spot = getattr(info, "last_price", None)
    except Exception:
        pass

    # Get ATR for context
    atr = None
    try:
        import yfinance as yf
        import numpy as np
        hist = yf.Ticker(ticker).history(period="3mo", interval="1d")
        if not hist.empty:
            prev = hist["Close"].shift(1)
            tr = np.maximum(hist["High"]-hist["Low"],
                 np.maximum(abs(hist["High"]-prev), abs(hist["Low"]-prev)))
            atr = round(float(tr.rolling(14).mean().iloc[-1]), 2)
    except Exception:
        pass

    is_spread       = config.get("is_spread", False)
    is_strangle     = config.get("is_strangle", False)
    is_condor       = config.get("is_condor", False)
    is_diagonal     = config.get("is_diagonal", False)
    is_diagonal_put = config.get("is_diagonal_put", False)
    is_debit_spread = config.get("is_debit_spread", False)
    is_straddle     = config.get("is_straddle", False)
    is_pmcc         = config.get("is_pmcc", False)
    is_perm          = config.get("is_perm", False)

    if is_diagonal:
        try:
            from helm.cli.diagonal import evaluate_diagonal, display_diagonal
            # W163 (s113): a full pin names its own pair from the chain, so an
            # empty screen must not end the command before the pin is read.
            _diag_pinned = (pin_strike is not None and pin_expiry is not None
                            and "--long-strike" in args and "--long-expiry" in args)
            spot_d, diagonals = evaluate_diagonal(ticker, allow_empty=_diag_pinned)
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            return
        display_diagonal(ticker, spot_d, diagonals, args)
        return

    if is_diagonal_put:
        try:
            from helm.cli.diagonal import evaluate_diagonal_put, display_diagonal_put
            spot_dp, diagonals_p = evaluate_diagonal_put(ticker)
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            return
        display_diagonal_put(ticker, spot_dp, diagonals_p, args)
        return

    if is_pmcc:
        try:
            from helm.cli.diagonal import evaluate_diagonal, display_diagonal, PMCC_CONFIG
            # s140: the same pin rule as DIAGONAL (W163) -- a full four-flag pin
            # names its own pair, so an empty PMCC screen must not refuse it.
            _pmcc_pinned = (pin_strike is not None and pin_expiry is not None
                            and "--long-strike" in args and "--long-expiry" in args)
            spot_pm, pmcc_d = evaluate_diagonal(ticker, PMCC_CONFIG, allow_empty=_pmcc_pinned)
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            return
        display_diagonal(ticker, spot_pm, pmcc_d, args, label="Poor Man's Covered Call (PMCC)",
                         strategy="PMCC")
        return

    if is_perm:
        try:
            from helm.cli.perm import evaluate_perm, display_perm
            spot_p, earn_d, days_earn, exit_d, cands = evaluate_perm(ticker)
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            return
        display_perm(ticker, spot_p, earn_d, days_earn, exit_d, cands, args)
        return

    if is_condor:
        try:
            condors = evaluate_condors(ticker, strategy, config, dte_target, top_n)
        except Exception as e:
            if _LEGS["spec"] is None:
                console.print(f"[red]Error:[/red] {e}")
                return
            # s126: named legs do not need HELM's candidates to be booked.
            console.print(f"[dim]HELM's candidates are unavailable ({e}); "
                          f"booking the named legs without entry greeks.[/dim]")
            condors = []

        if not condors:
            if _LEGS["spec"] is not None and "--confirm" in args:
                # s126: named legs are an identity, not a candidate.
                confirm_condor(ticker, strategy, [], config, spot, args)
                return
            console.print(f"[yellow]No iron condor contracts found matching criteria.[/yellow]")
            console.print(f"[dim]Try --dte with a different target.[/dim]")
            return

        display_condors(ticker, strategy, config, condors, spot, atr, account_id, args)
        return

    if is_strangle:
        try:
            strangles = evaluate_strangles(ticker, strategy, config, dte_target, top_n)
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            return

        if not strangles:
            console.print(f"[yellow]No strangle contracts found matching criteria.[/yellow]")
            console.print(f"[dim]Try --dte with a different target.[/dim]")
            return

        display_strangles(ticker, strategy, config, strangles, spot, atr, account_id, args)
        return

    if is_straddle:
        try:
            straddles = evaluate_straddles(ticker, strategy, config, dte_target, top_n)
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            return
        if not straddles:
            console.print(f"[yellow]No straddle contracts found matching criteria.[/yellow]")
            console.print(f"[dim]Try --dte with a different target, or check IVR (low IVR preferred).[/dim]")
            return
        display_straddles(ticker, strategy, config, straddles, spot, atr, account_id, args)
        return

    if is_debit_spread:
        try:
            debit_spreads = evaluate_debit_spreads(ticker, strategy, config, dte_target, top_n)
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            return
        if not debit_spreads:
            console.print(f"[yellow]No contracts found matching criteria.[/yellow]")
            console.print(f"[dim]Try --dte with a different target, or check helm screen output.[/dim]")
            return
        display_debit_spreads(ticker, strategy, config, debit_spreads, spot, atr, account_id, args)
        return

    if is_spread:
        try:
            spreads = evaluate_spreads(ticker, strategy, config, dte_target, top_n)
        except Exception as e:
            if _LEGS["spec"] is None:
                console.print(f"[red]Error:[/red] {e}")
                return
            # s126: named legs do not need HELM's candidates to be booked.
            console.print(f"[dim]HELM's candidates are unavailable ({e}); "
                          f"booking the named legs without entry greeks.[/dim]")
            spreads = []

        if not spreads:
            if _LEGS["spec"] is not None and "--confirm" in args:
                # s126: named legs are an identity, not a candidate.
                confirm_spread(ticker, strategy, [], config, spot, args)
                return
            console.print(f"[yellow]No spread contracts found matching criteria.[/yellow]")
            console.print(f"[dim]Try --dte with a different target.[/dim]")
            return

        display_spreads(ticker, strategy, config, spreads, spot, atr, account_id, args)
        return

    try:
        # W97 (s101): a pin is an identity, not a candidate. Give the pin
        # resolver W85's annotated list (enforce=False keeps refused
        # contracts) and skip top-N, so a contract the screen would not
        # PROPOSE can still be RECORDED. Unpinned callers are unchanged.
        _w97_pinned = pin_strike is not None and pin_expiry is not None
        contracts = evaluate_contracts(
            ticker, strategy, config, dte_target,
            10000 if _w97_pinned else top_n,
            enforce_long_gates=not _w97_pinned,
            # s130: the pinned strike is fetched even outside the 3xATR window
            pin=((float(pin_strike), str(pin_expiry)[:10]) if _w97_pinned else None))
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        return

    if not contracts:
        # HELM-101/113 s85: a declined name keeps its content. When the buy-side
        # gates emptied the board, name the gate and the closest miss -- "try
        # --dte" is the wrong lever for a breakeven needing 1.4x the expected
        # move, and pointing at it wastes the trader's next move.
        if strategy in LONG_SINGLE_FAMILY and LAST_LONG_REJECTS:
            console.print(f"[yellow]No {strategy} contracts pass the buy-side "
                          f"gates for {ticker}.[/yellow]")
            console.print()
            _summarize_long_rejects()
            console.print()
            return
        console.print(f"[yellow]No contracts found matching criteria.[/yellow]")
        console.print(f"[dim]Try --dte with a different target, or check helm screen output.[/dim]")
        return

    console.print()
    if spot:
        spot_str = f"Spot: [bold]${spot:.2f}[/bold]"
        atr_str = f"  ATR(14): ${atr:.2f}  →  1-ATR: ${spot-atr:.2f}  2-ATR: ${spot-2*atr:.2f}" if atr else ""
        console.print(f"  {spot_str}{atr_str}")
        console.print()

    # Results table. HELM-101 s84: the buy side gets its own column set --
    # what a debit costs, what it must outrun, and how much of it is air.
    _is_long_single = strategy in LONG_SINGLE_FAMILY

    if _is_long_single:
        t = Table(box=box.SIMPLE_HEAD, show_header=True, padding=(0,1), width=170)
        t.add_column("#",         width=4, no_wrap=True)
        t.add_column("Exp",       width=6, no_wrap=True)
        t.add_column("DTE",       justify="right", width=5, no_wrap=True)
        t.add_column("Strike",    justify="right", width=8, no_wrap=True)
        t.add_column("Mid",       justify="right", width=7, no_wrap=True)
        t.add_column("Spread%",   justify="right", width=8, no_wrap=True)
        t.add_column("Delta",     justify="right", width=7, no_wrap=True)
        t.add_column("θ/day",     justify="right", width=8, no_wrap=True)
        t.add_column("IV%",       justify="right", width=5, no_wrap=True)
        t.add_column("OI",        justify="right", width=7, no_wrap=True)
        t.add_column("Cost",      justify="right", width=10, no_wrap=True)
        t.add_column("B/E",       justify="right", width=8, no_wrap=True)
        t.add_column("Move%",     justify="right", width=7, no_wrap=True)
        t.add_column("ExpMv%",    justify="right", width=7, no_wrap=True)
        t.add_column("BE/Exp",    justify="right", width=7, no_wrap=True)
        t.add_column("Extr",      justify="right", width=9, no_wrap=True)
        t.add_column("Score",     justify="right", width=6, no_wrap=True)
        t.add_column("N",         justify="right", width=4, no_wrap=True)
        t.add_column("Source",    width=9, no_wrap=True)
    else:
        t = Table(box=box.SIMPLE_HEAD, show_header=True, padding=(0,1), width=170)
        t.add_column("Rank",     width=5, no_wrap=True)
        t.add_column("Exp",      width=8, no_wrap=True)
        t.add_column("DTE",      justify="right", width=5, no_wrap=True)
        t.add_column("Strike",   justify="right", width=8, no_wrap=True)
        t.add_column("Bid",      justify="right", width=6, no_wrap=True)
        t.add_column("Ask",      justify="right", width=6, no_wrap=True)
        t.add_column("Mid",      justify="right", width=6, no_wrap=True)
        t.add_column("Spread%",  justify="right", width=8, no_wrap=True)
        t.add_column("Delta",    justify="right", width=7, no_wrap=True)
        t.add_column("Theta",    justify="right", width=7, no_wrap=True)
        t.add_column("IV%",      justify="right", width=5, no_wrap=True)
        t.add_column("OI",       justify="right", width=7, no_wrap=True)
        t.add_column("Premium",  justify="right", width=9, no_wrap=True)
        t.add_column("Score",    justify="right", width=6, no_wrap=True)
        t.add_column("Contracts",justify="right", width=9, no_wrap=True)
        t.add_column("Source",   width=10, no_wrap=True)

    from helm.entry_bands import effective_bands as _eff_bands
    from helm import risk_cap as _risk_cap_sp
    for rank, c in enumerate(contracts, 1):
        # Suggest contracts
        suggested, _row_binding, _row_note = suggest_contracts(
            strategy, c["strike"], c["mid"], account_id, ticker=ticker,
            iv=c.get("iv"), dte=c.get("dte"), spot=spot,
            spread_pct=_risk_cap_sp.spread_pct_of(c))

        spread_str = spread_flag(c.get("spread_pct"))
        # HELM-135 (W71): flag against the band actually ENFORCED, not the
        # looser config one. A display that calls 0.38 in-band while the gate
        # refuses it is the exact confusion this issue is about.
        _disp_bands, _ = _eff_bands(strategy, config)
        delta_str  = delta_flag(c.get("delta"), _disp_bands["delta_min"],
                                _disp_bands["delta_max"], config["delta_sweet"])
        theta_str  = f"${c['theta']:.3f}" if c.get("theta") else "--"
        iv_str     = f"{c['iv']:.0f}%" if c.get("iv") else "--"
        premium_str = f"${(c.get('premium_total') or c.get('mid',0)*100):.0f}/contract"
        score_str  = f"{c['score']:.0f}"

        # Rank indicator
        rank_str = "[green]#1[/green]" if rank == 1 else                    "[cyan]#2[/cyan]" if rank == 2 else                    "[yellow]#3[/yellow]" if rank == 3 else f"#{rank}"

        if _is_long_single:
            # Cost is money leaving, so it is never green here.
            cost_str = f"[red]${(c.get('premium_total') or c.get('mid',0)*100):,.0f}[/red]"
            _th = abs(c.get("theta") or 0)
            theta_day = f"[red]-${_th*100:,.0f}[/red]" if _th else "--"
            be = c.get("breakeven")
            be_str = f"${be:.2f}" if be else "--"
            move_pct = ((be - spot) / spot * 100) if (be and spot) else None
            move_str = f"{move_pct:+.1f}%" if move_pct is not None else "--"
            em = c.get("exp_move")
            em_str = f"{(em / spot * 100):.1f}%" if (em and spot) else "--"
            br = c.get("be_ratio")
            if br is None:
                br_str = "--"
            elif br <= 0.75:
                br_str = f"[green]{br:.2f}x[/green]"
            elif br <= 1.00:
                br_str = f"[yellow]{br:.2f}x[/yellow]"
            else:
                br_str = f"[red]{br:.2f}x[/red]"
            # Extrinsic = the part of the debit that is pure time value.
            _k = c.get("strike") or 0
            _intrinsic = (max(0.0, spot - _k) if c.get("opt_type") == "CALL"
                          else max(0.0, _k - spot)) if spot else 0.0
            _extr = (c.get("mid") or 0) - _intrinsic
            extr_str = f"${_extr*100:,.0f}"

            t.add_row(
                rank_str,
                c["expiration"][5:],  # MM-DD
                str(c["dte"]),
                f"${c['strike']:.1f}",
                f"${c['mid']:.2f}",
                spread_str,
                delta_str,
                theta_day,
                iv_str,
                f"{c['oi']:,}",
                cost_str,
                be_str,
                move_str,
                em_str,
                br_str,
                extr_str,
                score_str,
                f"[bold]{suggested}[/bold]",
                f"[dim]{c.get('source', 'yf')}[/dim]",
            )
        else:
            t.add_row(
                rank_str,
                c["expiration"][5:],  # MM-DD
                str(c["dte"]),
                f"${c['strike']:.1f}",
                f"${c['bid']:.2f}",
                f"${c['ask']:.2f}",
                f"${c['mid']:.2f}",
                spread_str,
                delta_str,
                theta_str,
                iv_str,
                f"{c['oi']:,}",
                premium_str,
                score_str,
                f"[bold]{suggested}[/bold]",
                f"[dim]{c.get('source', 'yf')}[/dim]",
            )

    console.print(f"[bold]Top {len(contracts)} contracts — {ticker} {strategy}[/bold]")
    console.print()
    console.print(t)
    if _is_long_single and LAST_LONG_REJECTS:
        _summarize_long_rejects(compact=True)
    console.print()

    # Best contract summary
    best = contracts[0]
    suggested, _best_binding, _best_note = suggest_contracts(
        strategy, best["strike"], best["mid"], account_id, ticker=ticker,
        iv=best.get("iv"), dte=best.get("dte"), spot=spot,
        spread_pct=_risk_cap_sp.spread_pct_of(best))
    total_premium = round(best["mid"] * 100 * suggested, 2)
    # One wording source (risk_cap.size_decision): a floored 1 says "floored",
    # never "sized by the cap".
    _cap_note = f" ({_best_note})" if _best_note else ""

    # HELM-110 s85: 0 means sizing DECLINED -- a covered call with no round
    # lot, a CSP over its cap (W160), a long call whose one contract is over
    # $5,000 (W201).
    if suggested <= 0:
        if _best_binding == _risk_cap_sp.W189_SPREAD:
            _size_line = (f"  [red]Declined:[/red] {_best_note} -- a tighter contract, skip "
                          f"it, or type a count at --confirm to override\n")
        elif strategy == "CSP":
            _size_line = (f"  [red]Declined:[/red] {_best_note} -- a put spread, skip "
                          f"it, or type a count at --confirm to override\n")
        elif strategy != "COVERED_CALL":
            _size_line = (f"  [red]Declined:[/red] {_best_note} -- nothing is recorded "
                          f"unless you type a count\n")
        else:
            _size_line = (f"  [red]Not sizeable:[/red] stock_positions holds no "
                          f"round lot for {ticker}, so this call would be naked "
                          f"rather than covered\n")
    elif _is_long_single:
        _size_line = (f"  Suggested: [bold]{suggested} contract(s)[/bold] @ "
                      f"${best['mid']:.2f} = [red]${total_premium:,.0f} cost "
                      f"-- this is the max loss[/red]{_cap_note}\n")
    else:
        _size_line = (f"  Suggested: [bold]{suggested} contract(s)[/bold] @ "
                      f"${best['mid']:.2f} = "
                      f"[green]${total_premium:.0f} premium[/green]{_cap_note}\n")

    if _is_long_single:
        # HELM-101 s84: for a buyer that figure is the max loss, not income.
        _be = best.get("breakeven")
        _br = best.get("be_ratio")
        _be_line = (f"  B/E: ${_be:.2f}"
                    + (f"  ({((_be-spot)/spot*100):+.1f}% from spot)" if spot else "")
                    + (f"  |  {_br:.2f}x the expected move" if _br else "")
                    + "\n") if _be else ""
        console.print(Panel(
            f"[bold green]Top pick:[/bold green] {ticker} {best['opt_type']} "
            f"${best['strike']:.1f} {best['expiration']} ({best['dte']}d)\n"
            f"  Mid: ${best['mid']:.2f}  |  Delta: {best.get('delta', '--')}  |  "
            f"Spread: {best.get('spread_pct', '--')}%  |  OI: {best['oi']:,}\n"
            + _be_line + _size_line + "\n"
            + f"[dim]To open: [bold]helm open {ticker} {strategy} --confirm[/bold][/dim]",
            title="Recommendation",
            border_style="green"
        ))
    else:
        console.print(Panel(
            f"[bold green]Top pick:[/bold green] {ticker} {best['opt_type']} "
            f"${best['strike']:.1f} {best['expiration']} ({best['dte']}d)\n"
            f"  Mid: ${best['mid']:.2f}  |  Delta: {best.get('delta', '--')}  |  "
            f"Spread: {best.get('spread_pct', '--')}%  |  OI: {best['oi']:,}\n"
            + _size_line + "\n"
            + f"[dim]To open: [bold]helm open {ticker} {strategy} --confirm[/bold][/dim]",
            title="Recommendation",
            border_style="green"
        ))
    console.print()

    # --confirm flow
    if "--confirm" in args:
        # Fetch scan data for entry snapshot context
        scan_data = None
        try:
            from helm.cli.scan_cmd import fetch_technicals
            console.print("[dim]Fetching technical context for entry snapshot...[/dim]")
            scan_data = fetch_technicals(ticker)
        except Exception:
            pass
        confirm_and_log(ticker, strategy, contracts, config, spot, scan_data,
                        pin_strike=pin_strike, pin_expiry=pin_expiry)


if __name__ == "__main__":
    run()

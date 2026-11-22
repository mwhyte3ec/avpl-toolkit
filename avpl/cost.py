"""EST_COST estimates from local profile pricing. Estimate only; never bills."""

from __future__ import annotations

from typing import Any

from .analysis import fmt_num, has_file
from .model import Clip
from .parser import parse_seconds


_CONF_RANK = {"verified": 0, "observed": 1, "unverified": 2, "best_guess": 3}


def _round(value: float) -> float:
    return round(value + 0.0, 6)


def estimate(clips: list[Clip], profiles: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    """Return a cost_estimate object, or None when no usable pricing exists."""
    per_clip: list[dict[str, Any]] = []
    terms: list[str] = []
    total = 0.0
    status = "verified"
    meta: dict[str, Any] = {}
    confidence = "verified"
    for clip in clips:
        profile = profiles.get(clip.index)
        if profile is None:
            continue
        pricing = profile.get("pricing") or {}
        resolutions = pricing.get("resolutions") or {}
        dur_stmt = clip.get("DURATION")
        if dur_stmt is None:
            continue
        seconds = parse_seconds(dur_stmt.value)
        if seconds is None:
            continue
        res_stmt = clip.get("RESOLUTION")
        native = ((profile.get("limits") or {}).get("resolution") or {}).get("native")
        resolution = res_stmt.value.strip() if res_stmt is not None else native
        tier = resolutions.get(resolution or "") or {}
        if "amount" not in tier:
            if resolution and resolution in resolutions:
                status = "unverified"
            meta.setdefault("unpriced", []).append(clip.index)
            continue
        rate = float(tier["amount"])
        if tier.get("status") != "verified":
            status = "unverified" if tier.get("status") != "observed" else "observed"
        clip_conf = "best_guess" if pricing.get("estimate_basis") == "best_guess" else (
            tier.get("status") if tier.get("status") in ("verified", "observed") else "unverified")
        if _CONF_RANK[clip_conf] > _CONF_RANK[confidence]:
            confidence = clip_conf
        if clip_conf == "best_guess" and pricing.get("basis"):
            meta["basis"] = pricing["basis"]
        fee = 0.0
        first = pricing.get("first_frame") or {}
        uses_start = has_file(clip.get("START"))
        if uses_start and "amount" in first:
            fee = float(first["amount"])
        value = _round(seconds * rate + fee)
        total += value
        dur_out: int | float = int(seconds) if float(seconds).is_integer() else seconds
        per_clip.append({"clip": clip.index, "duration_seconds": dur_out, "estimate": value})
        term = f"{fmt_num(seconds)} x {fmt_num(rate)}"
        if fee:
            term += f" + {fmt_num(fee)}"
        terms.append(term)
        meta.update({
            "currency": pricing.get("currency", "USD"),
            "resolution": resolution,
            "per_second": rate,
            "first_frame_fee": float(first["amount"]) if "amount" in first else None,
            "source": pricing.get("source"),
            "checked": tier.get("checked") or pricing.get("checked"),
            "unverified_tiers": sorted(
                k for k, v in resolutions.items() if "amount" not in v or v.get("status") != "verified"
            ),
        })
    if not per_clip:
        return None
    if meta.get("unpriced"):
        status = "unverified"
        if _CONF_RANK[confidence] < _CONF_RANK["unverified"]:
            confidence = "unverified"
    out: dict[str, Any] = {
        "currency": meta["currency"],
        "total": _round(total),
        "status": status,
        "resolution": meta["resolution"],
        "per_second": meta["per_second"],
    }
    if meta.get("first_frame_fee") is not None:
        out["first_frame_fee"] = meta["first_frame_fee"]
    if len(terms) == 1:
        out["formula"] = f"seconds x per-second rate + first-frame fee ({terms[0]})"
    else:
        out["formula"] = "sum over clips of (seconds x per-second rate + first-frame fee) (" + " + ".join(
            f"({t})" for t in terms) + ")"
    if meta.get("source"):
        out["source"] = meta["source"]
    out["confidence"] = confidence
    if meta.get("basis"):
        out["basis"] = meta["basis"]
    note = f"Estimate only, {meta['resolution']} {status}"
    if confidence == "best_guess":
        note = f"Best guess only (not a verified price), {meta['resolution']} {status}"
    if meta.get("checked"):
        note += f" {meta['checked']}"
    note += ". The library and CLI never bill, call a model, or touch the network."
    tiers = meta.get("unverified_tiers") or []
    if confidence == "best_guess":
        note += " The rate is a documented placeholder (see basis); do not treat it as a quote."
    elif tiers:
        names = " and ".join(tiers) if len(tiers) <= 2 else ", ".join(tiers)
        note += f" {names} rates are not verified; an estimate at those tiers would be marked unverified."
    if meta.get("unpriced"):
        note += " Clips " + ", ".join(str(i) for i in meta["unpriced"]) + " have no verified rate and are not included in the total."
    out["note"] = note
    out["per_clip"] = per_clip
    return out

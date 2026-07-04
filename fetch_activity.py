#!/usr/bin/env python3
"""
Polymarket activity fetcher — workaround for Bullpen CLI #23 (isCombo parlay rows).

Public endpoint: https://data-api.polymarket.com/activity
No authentication required for wallet activity reads.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import httpx

DATA_API = "https://data-api.polymarket.com/activity"
DEFAULT_TIMEOUT_S = 30.0


def fetch_raw_activity(
    address: str,
    *,
    limit: int,
    activity_type: str | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> list[dict[str, Any]]:
    params: dict[str, str | int] = {
        "user": address.strip(),
        "limit": max(1, min(limit, 500)),
    }
    if activity_type:
        params["type"] = activity_type.upper()

    with httpx.Client(timeout=timeout_s) as client:
        resp = client.get(DATA_API, params=params)
        resp.raise_for_status()
        data = resp.json()

    if not isinstance(data, list):
        raise ValueError(f"unexpected data-api response type: {type(data).__name__}")
    return [row for row in data if isinstance(row, dict)]


def normalize_row(row: dict[str, Any], *, include_combo: bool) -> dict[str, Any] | None:
    """Map data-api camelCase → stable snake_case; skip or soft-tag combo rows."""
    is_combo = bool(row.get("isCombo"))
    if is_combo and not include_combo:
        return None

    slug = str(row.get("slug") or "").strip()
    outcome = str(row.get("outcome") or "").strip()
    event_slug = str(row.get("eventSlug") or "").strip()

    normalized: dict[str, Any] = {
        "proxy_wallet": row.get("proxyWallet"),
        "timestamp": row.get("timestamp"),
        "type": row.get("type"),
        "side": row.get("side"),
        "size": row.get("size"),
        "usdc_size": row.get("usdcSize"),
        "price": row.get("price"),
        "asset": row.get("asset"),
        "condition_id": row.get("conditionId"),
        "transaction_hash": row.get("transactionHash"),
        "title": row.get("title"),
        "slug": slug or None,
        "event_slug": event_slug or None,
        "outcome": outcome or None,
        "outcome_index": row.get("outcomeIndex"),
        "name": row.get("name"),
        "pseudonym": row.get("pseudonym"),
        "is_combo": is_combo,
    }

    if is_combo:
        normalized["combo_partial"] = True
        normalized["skip_reason"] = "isCombo=true — empty slug/outcome; Bullpen CLI #23"

    return normalized


def build_payload(
    address: str,
    rows: list[dict[str, Any]],
    *,
    limit: int,
    include_combo: bool,
    skipped_combos: int,
) -> dict[str, Any]:
    return {
        "ok": True,
        "source": "polymarket-data-api",
        "workaround_for": "https://github.com/BullpenFi/bullpen-cli-releases/issues/23",
        "address": address.lower(),
        "requested_limit": limit,
        "raw_count": len(rows),
        "activity_count": len(rows) - skipped_combos if not include_combo else len(rows),
        "skipped_combo_count": skipped_combos,
        "include_combo": include_combo,
        "activities": rows,
    }


def fetch_activity(
    address: str,
    *,
    limit: int = 10,
    activity_type: str | None = "TRADE",
    include_combo: bool = False,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    raw = fetch_raw_activity(
        address,
        limit=limit,
        activity_type=activity_type,
        timeout_s=timeout_s,
    )

    activities: list[dict[str, Any]] = []
    skipped = 0
    for row in raw:
        norm = normalize_row(row, include_combo=include_combo)
        if norm is None:
            skipped += 1
            continue
        activities.append(norm)

    return build_payload(
        address,
        activities,
        limit=limit,
        include_combo=include_combo,
        skipped_combos=skipped,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch Polymarket wallet activity (Bullpen CLI #23 workaround)",
    )
    parser.add_argument("--address", required=True, help="0x proxy wallet address")
    parser.add_argument("--limit", type=int, default=10, help="Max activity rows (default: 10)")
    parser.add_argument(
        "--type",
        default="TRADE",
        help="Activity type filter: TRADE, REDEEM, etc. (default: TRADE)",
    )
    parser.add_argument(
        "--include-combo",
        action="store_true",
        help="Include isCombo parlay rows as combo_partial records (default: skip)",
    )
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S)
    parser.add_argument("--output", choices=("json",), default="json")
    args = parser.parse_args(argv)

    try:
        payload = fetch_activity(
            args.address,
            limit=args.limit,
            activity_type=args.type or None,
            include_combo=args.include_combo,
            timeout_s=args.timeout,
        )
    except httpx.HTTPStatusError as exc:
        err = {
            "ok": False,
            "error": f"data-api HTTP {exc.response.status_code}",
            "detail": exc.response.text[:500],
        }
        print(json.dumps(err, indent=2))
        return 1
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

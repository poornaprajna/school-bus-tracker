#!/usr/bin/env python3
"""
simulate_bus.py — post moving bus telemetry to the backend.

Usage examples:
  # Circle route around downtown Boston, 2s interval
  python simulate_bus.py --bus-id 00000000-0000-0000-0000-000000000000

  # Custom backend + faster updates
  python simulate_bus.py --bus-id <BUS_UUID> --backend http://localhost:8080 --interval 1.0

  # Line route between two coordinates, bouncing back & forth
  python simulate_bus.py --bus-id <BUS_UUID> --pattern line --start 42.3601,-71.0589 --end 42.3501,-71.0700

  # Random walk starting near a point
  python simulate_bus.py --bus-id <BUS_UUID> --pattern random --center 42.3601,-71.0589
"""

import argparse
import math
import random
import sys
import time
from typing import Iterator, Tuple, List

try:
    import requests
except ModuleNotFoundError:
    print("This script requires the 'requests' package. Install with:\n  pip install requests", file=sys.stderr)
    sys.exit(1)

def now_ms() -> int:
    return int(time.time() * 1000)

def parse_latlon(s: str) -> Tuple[float, float]:
    try:
        lat_str, lon_str = s.split(",")
        return float(lat_str.strip()), float(lon_str.strip())
    except Exception as e:
        raise argparse.ArgumentTypeError(f"Invalid lat,lon value: {s}") from e

def circle_route(center: Tuple[float, float], radius_km: float, points: int = 360) -> List[Tuple[float, float]]:
    lat0, lon0 = center
    # Approx degrees per km (varies with latitude; this is fine for a sim)
    deg_per_km_lat = 1.0 / 110.574
    deg_per_km_lon = 1.0 / (111.320 * math.cos(math.radians(lat0)))
    rlat = radius_km * deg_per_km_lat
    rlon = radius_km * deg_per_km_lon
    return [
        (lat0 + rlat * math.cos(2 * math.pi * i / points),
         lon0 + rlon * math.sin(2 * math.pi * i / points))
        for i in range(points)
    ]

def line_route(start: Tuple[float, float], end: Tuple[float, float], steps: int = 200) -> List[Tuple[float, float]]:
    lat1, lon1 = start
    lat2, lon2 = end
    return [
        (lat1 + (lat2 - lat1) * i / (steps - 1),
         lon1 + (lon2 - lon1) * i / (steps - 1))
        for i in range(steps)
    ] + [
        (lat2 + (lat1 - lat2) * i / (steps - 1),
         lon2 + (lon1 - lon2) * i / (steps - 1))
        for i in range(steps)
    ]

def random_walk(center: Tuple[float, float], step_m: float = 25.0) -> Iterator[Tuple[float, float]]:
    """Infinite random walk around a center point."""
    lat, lon = center
    while True:
        # convert meters to degrees
        # 1 deg lat ~ 111_320 m; 1 deg lon ~ 111_320 * cos(lat) m
        dlat = (random.uniform(-step_m, step_m)) / 111_320.0
        dlon = (random.uniform(-step_m, step_m)) / (111_320.0 * math.cos(math.radians(lat)) or 1e-6)
        lat += dlat
        lon += dlon
        yield (lat, lon)

def kmh_between(p1: Tuple[float, float], p2: Tuple[float, float], seconds: float) -> float:
    """Rough speed estimate from two points and elapsed seconds."""
    lat1, lon1 = p1
    lat2, lon2 = p2
    # Haversine distance in meters
    R = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlmb/2)**2
    d = 2 * R * math.atan2(math.sqrt(a), math.sqrt(1-a))  # meters
    mps = d / max(seconds, 1e-6)
    return mps * 3.6  # km/h

def path_iterator(pattern: str,
                  center: Tuple[float, float],
                  radius_km: float,
                  start: Tuple[float, float] = None,
                  end: Tuple[float, float] = None) -> Iterator[Tuple[float, float]]:
    if pattern == "circle":
        pts = circle_route(center, radius_km, points=360)
        i = 0
        while True:
            yield pts[i % len(pts)]
            i += 1
    elif pattern == "line":
        if not start or not end:
            raise ValueError("Line pattern needs --start and --end coordinates")
        pts = line_route(start, end, steps=200)
        i = 0
        while True:
            yield pts[i % len(pts)]
            i += 1
    elif pattern == "random":
        yield from random_walk(center, step_m=25.0)
    else:
        raise ValueError(f"Unknown pattern: {pattern}")

def main():
    ap = argparse.ArgumentParser(description="Simulate a moving bus and post telemetry.")
    ap.add_argument("--bus-id", required=True, help="Bus UUID from backend")
    ap.add_argument("--backend", default="http://localhost:8080", help="Backend base URL (default: %(default)s)")
    ap.add_argument("--interval", type=float, default=2.0, help="Seconds between telemetry posts (default: %(default)s)")
    ap.add_argument("--pattern", choices=["circle","line","random"], default="circle", help="Movement pattern")
    ap.add_argument("--center", type=parse_latlon, default=(42.3601, -71.0589), help="Center lat,lon for circle/random")
    ap.add_argument("--radius-km", type=float, default=2.0, help="Circle radius in km (default: %(default)s)")
    ap.add_argument("--start", type=parse_latlon, help="Start lat,lon for line pattern")
    ap.add_argument("--end", type=parse_latlon, help="End lat,lon for line pattern")
    ap.add_argument("--speed-min", type=float, default=18.0, help="Min speed km/h hint (default: %(default)s)")
    ap.add_argument("--speed-max", type=float, default=36.0, help="Max speed km/h hint (default: %(default)s)")
    ap.add_argument("--verbose", action="store_true", help="Print each payload & response")
    args = ap.parse_args()

    url = args.backend.rstrip("/") + "/api/telemetry"
    it = path_iterator(args.pattern, args.center, args.radius_km, args.start, args.end)

    prev = next(it)
    prev_ts = time.time()

    print(f"Starting bus sim for {args.bus_id} → {url}")
    if args.pattern == "circle":
        print(f"Pattern: circle around {args.center} (radius {args.radius_km} km)")
    elif args.pattern == "line":
        print(f"Pattern: line {args.start} ↔ {args.end}")
    else:
        print(f"Pattern: random walk near {args.center}")

    session = requests.Session()
    try:
        while True:
            point = next(it)
            t = time.time()
            # Estimate speed from step + add small random variance within min/max bounds
            est = kmh_between(prev, point, max(t - prev_ts, args.interval))
            hint = random.uniform(args.speed_min, args.speed_max)
            speed_kmh = max(min(est if est > 1 else hint, args.speed_max), args.speed_min)

            payload = {
                "busId": args.bus_id,
                "lat": round(point[0], 6),
                "lon": round(point[1], 6),
                "speedKmh": round(speed_kmh, 2),
                "ts": now_ms()
            }

            try:
                resp = session.post(url, json=payload, timeout=5)
                if args.verbose or resp.status_code >= 300:
                    print(f"[{time.strftime('%H:%M:%S')}] {resp.status_code} {resp.reason}  →  {payload}")
            except requests.RequestException as e:
                print(f"[{time.strftime('%H:%M:%S')}] ERROR posting telemetry: {e}")

            prev, prev_ts = point, t
            time.sleep(max(args.interval, 0.2))
    except KeyboardInterrupt:
        print("\nStopped.")

if __name__ == "__main__":
    main()


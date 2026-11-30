"""
================================================================================
Civic Clean AI - Module 3: Synthetic Historical Reports Generator
================================================================================

TRANSPARENCY & DATASET DISCLOSURE:
----------------------------------
This script generates a synthetic historical civic complaints dataset (500-800 reports).
Reason & Limitation:
  High-resolution, geotagged civic garbage complaint time-series data with precise
  timestamps is not publicly accessible for Indian metropolitan cities (e.g. Delhi NCR).
  In real municipal deployments, this data is accumulated directly through citizen
  app usage over months. For hackathon demonstration, algorithmic validation, and
  testing the DBSCAN clustering and time-series forecasting pipelines, synthetic
  historical data with realistic spatio-temporal dynamics is generated.

Realistic Injected Dynamics:
  1. 5 Urban Hotspot Centers (60% of points):
     - Chandni Chowk Wholesale Market Hub (28.6562, 77.2300)
     - Lajpat Nagar Central Market (28.5700, 77.2400)
     - Karol Bagh Commercial Interchange (28.6469, 77.1895)
     - Rohini Sector 14 Transport Hub (28.7180, 77.1250)
     - Saket Commercial & Mall District (28.5245, 77.2155)
     Points cluster tightly around these hubs using Gaussian distribution.
  2. Citywide Random Scatter (40% of points):
     Evenly distributed noise across the broader Delhi NCR bounding box.
  3. Temporal Bias:
     Spans the past 90 days. Weekends (Saturday & Sunday) receive ~30% higher
     complaint density due to market footfall and residential cleanups.
  4. Severity Skew:
     - Commercial hotspots skew toward 'medium' and 'large_dump' (heavy municipal waste).
     - Scattered citywide points skew toward 'small_litter' (casual pedestrian waste).

Artifacts:
  - backend/ml_training/data/synthetic_historical_reports.csv
  - SQLite database `reports` table (with `is_synthetic = 1`)
"""

import os
import sys
import csv
import random
import argparse
from datetime import datetime, timedelta
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"
CSV_OUTPUT_PATH = DATA_DIR / "synthetic_historical_reports.csv"

# ------------------------------------------------------------------------------
# 1. Hotspot Centers & Geographic Configuration (Delhi NCR)
# ------------------------------------------------------------------------------
HOTSPOT_CENTERS = [
    {
        "name": "Chandni Chowk Market Hub",
        "lat": 28.6562,
        "lon": 77.2300,
        "noise_deg": 0.0055  # ~600m spread
    },
    {
        "name": "Lajpat Nagar Commercial Hub",
        "lat": 28.5700,
        "lon": 77.2400,
        "noise_deg": 0.0060  # ~650m spread
    },
    {
        "name": "Karol Bagh Commercial Interchange",
        "lat": 28.6469,
        "lon": 77.1895,
        "noise_deg": 0.0050  # ~550m spread
    },
    {
        "name": "Rohini Transport Terminal",
        "lat": 28.7180,
        "lon": 77.1250,
        "noise_deg": 0.0065  # ~700m spread
    },
    {
        "name": "Saket Commercial Zone",
        "lat": 28.5245,
        "lon": 77.2155,
        "noise_deg": 0.0055  # ~600m spread
    }
]

# Delhi NCR Bounding Box for background noise
BBOX_LAT_MIN = 28.4500
BBOX_LAT_MAX = 28.7500
BBOX_LON_MIN = 77.0500
BBOX_LON_MAX = 77.3500

DEFAULT_COUNT = 650
PAST_DAYS = 90


def generate_weighted_date(start_date: datetime, end_date: datetime) -> datetime:
    """
    Generates a timestamp within [start_date, end_date].
    Injects a 30% higher probability on weekends (Saturday=5, Sunday=6).
    """
    total_days = (end_date.date() - start_date.date()).days
    while True:
        offset_days = random.randint(0, total_days)
        candidate_date = start_date + timedelta(days=offset_days)
        
        # Saturday is 5, Sunday is 6
        is_weekend = candidate_date.weekday() in (5, 6)
        
        # Acceptance probability: weekends have 1.3 relative weight vs weekdays 1.0
        # If weekend, accept with probability 1.0; if weekday, accept with probability 1.0 / 1.3 ≈ 0.77
        if is_weekend or random.random() < (1.0 / 1.3):
            # Add random hour, minute, second
            random_hour = random.randint(7, 21)
            random_min = random.randint(0, 59)
            random_sec = random.randint(0, 59)
            return candidate_date.replace(hour=random_hour, minute=random_min, second=random_sec)


def generate_synthetic_data(num_records: int = DEFAULT_COUNT) -> list:
    """
    Generates synthetic historical records combining clustered hubs and citywide scatter.
    """
    records = []
    end_date = datetime.now()
    start_date = end_date - timedelta(days=PAST_DAYS)

    # 60% points in hotspots, 40% points scattered randomly
    num_clustered = int(num_records * 0.60)
    num_scattered = num_records - num_clustered

    print(f"Generating {num_records} synthetic historical reports:")
    print(f"  - Hotspot cluster reports: {num_clustered} (60%) across {len(HOTSPOT_CENTERS)} hubs")
    print(f"  - Citywide scattered noise: {num_scattered} (40%)")
    print(f"  - Time span: Past {PAST_DAYS} days (with +30% weekend density bias)")

    # 1. Generate Hotspot Clusters
    for _ in range(num_clustered):
        hub = random.choice(HOTSPOT_CENTERS)
        lat = random.gauss(hub["lat"], hub["noise_deg"])
        lon = random.gauss(hub["lon"], hub["noise_deg"])
        date_val = generate_weighted_date(start_date, end_date)

        # Severity skew for commercial hotspots: heavy waste accumulates faster
        # 55% medium, 35% large_dump, 10% small_litter
        rand_sev = random.random()
        if rand_sev < 0.55:
            severity = "medium"
        elif rand_sev < 0.90:
            severity = "large_dump"
        else:
            severity = "small_litter"

        records.append({
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "date": date_val.isoformat(),
            "severity": severity,
            "hub_name": hub["name"],
            "is_cluster": True
        })

    # 2. Generate Citywide Scattered Points
    for _ in range(num_scattered):
        lat = random.uniform(BBOX_LAT_MIN, BBOX_LAT_MAX)
        lon = random.uniform(BBOX_LON_MIN, BBOX_LON_MAX)
        date_val = generate_weighted_date(start_date, end_date)

        # Severity skew for scattered noise: casual litter
        # 65% small_litter, 25% medium, 10% large_dump
        rand_sev = random.random()
        if rand_sev < 0.65:
            severity = "small_litter"
        elif rand_sev < 0.90:
            severity = "medium"
        else:
            severity = "large_dump"

        records.append({
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "date": date_val.isoformat(),
            "severity": severity,
            "hub_name": "Random City Scatter",
            "is_cluster": False
        })

    # Shuffle records so dates and locations are interleaved
    random.shuffle(records)
    return records


def save_to_csv(records: list, file_path: Path):
    """Saves records to CSV format."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", newline="", encoding="utf-8") as f:
        fieldnames = ["latitude", "longitude", "date", "severity", "hub_name", "is_cluster"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)
    print(f"[OK] Saved {len(records)} records to CSV: {file_path}")


def save_to_database(records: list):
    """
    Inserts records into SQLite database `reports` table with `is_synthetic = 1`.
    Ensures they are clearly tagged and don't mix with real citizen submissions.
    """
    # Import database module from backend
    sys.path.insert(0, str(BASE_DIR.parent))
    from backend.database import get_db, init_db

    init_db()
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check if citizen user exists for foreign key
        cursor.execute("SELECT id FROM users LIMIT 1;")
        user_row = cursor.fetchone()
        user_id = user_row["id"] if user_row else 1

        # Check existing synthetic records
        cursor.execute("SELECT COUNT(*) as count FROM reports WHERE is_synthetic = 1;")
        existing_count = cursor.fetchone()["count"]

        if existing_count > 0:
            print(f"[Notice] Database already contains {existing_count} synthetic historical reports. Replacing with fresh dataset...")
            cursor.execute("DELETE FROM reports WHERE is_synthetic = 1;")

        db_rows = []
        for r in records:
            photo = "/uploads/sample_garbage_1.svg"
            desc = f"[SYNTHETIC_DATASET] Historical report near {r['hub_name']}"
            db_rows.append((
                user_id,
                photo,
                r["latitude"],
                r["longitude"],
                desc,
                r["severity"],
                1,      # is_verified
                0.92,   # confidence
                None,   # cluster_id (will be tagged by DBSCAN)
                "Cleaned", # Historical reports are marked Cleaned
                r["date"],
                r["date"],
                1       # is_synthetic = 1
            ))

        cursor.executemany(
            """
            INSERT INTO reports (
                user_id, photo_path, latitude, longitude, description,
                severity, is_verified, confidence, cluster_id, status,
                created_at, updated_at, is_synthetic
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            db_rows
        )
    print(f"[OK] Successfully committed {len(records)} synthetic historical reports into database.")


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic historical reports for Module 3 Hotspot Detection")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT,
                        help=f"Number of synthetic reports to generate (default: {DEFAULT_COUNT})")
    parser.add_argument("--no_db", action="store_true",
                        help="Skip inserting into SQLite database (CSV only)")
    args = parser.parse_args()

    records = generate_synthetic_data(num_records=args.count)
    save_to_csv(records, CSV_OUTPUT_PATH)

    if not args.no_db:
        save_to_database(records)

    print("\n=================================================================")
    print("[SUCCESS] Synthetic historical data generation complete!")
    print(f"CSV file: {CSV_OUTPUT_PATH}")
    print("Database: Updated `reports` table (tagged with is_synthetic = 1)")
    print("=================================================================\n")


if __name__ == "__main__":
    main()

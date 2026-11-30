import os
from datetime import datetime, timedelta
from .database import init_db, get_db
from .routes.auth import hash_password

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def create_svg_placeholder(filename: str, title: str, subtitle: str, color_hex: str):
    filepath = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(filepath):
        return
    svg_content = f"""<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400" viewBox="0 0 600 400">
  <defs>
    <linearGradient id="grad_{color_hex[1:]}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:{color_hex};stop-opacity:0.9" />
      <stop offset="100%" style="stop-color:#0f172a;stop-opacity:0.95" />
    </linearGradient>
  </defs>
  <rect width="600" height="400" fill="url(#grad_{color_hex[1:]})" rx="16"/>
  <circle cx="300" cy="140" r="50" fill="rgba(255,255,255,0.12)"/>
  <path d="M280 120 h40 v40 h-40 z M290 110 h20 v6 h-20 z M275 116 h50 v6 h-50 z M286 132 v20 M295 132 v20 M304 132 v20 M313 132 v20" fill="none" stroke="#ffffff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="300" y="230" font-family="system-ui, -apple-system, sans-serif" font-size="24" font-weight="700" fill="#ffffff" text-anchor="middle">{title}</text>
  <text x="300" y="265" font-family="system-ui, -apple-system, sans-serif" font-size="15" fill="#cbd5e1" text-anchor="middle">{subtitle}</text>
  <rect x="220" y="300" width="160" height="32" rx="16" fill="rgba(255,255,255,0.2)"/>
  <text x="300" y="321" font-family="system-ui, -apple-system, sans-serif" font-size="12" font-weight="600" fill="#ffffff" text-anchor="middle">Civic Clean AI Verification</text>
</svg>"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(svg_content)


def seed_database():
    init_db()

    with get_db() as conn:
        cursor = conn.cursor()

        # Check or insert demo citizen
        cursor.execute("SELECT id FROM users WHERE email = ?;", ("citizen@example.com",))
        citizen_row = cursor.fetchone()
        if not citizen_row:
            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash, role, reputation_score)
                VALUES (?, ?, ?, ?, ?);
                """,
                ("Rahul Sharma", "citizen@example.com", hash_password("password123"), "citizen", 45)
            )
            citizen_id = cursor.lastrowid
        else:
            citizen_id = citizen_row["id"]

        # Check or insert demo MCD staff
        cursor.execute("SELECT id FROM users WHERE email = ?;", ("mcd@delhi.gov.in",))
        mcd_row = cursor.fetchone()
        if not mcd_row:
            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash, role, reputation_score)
                VALUES (?, ?, ?, ?, ?);
                """,
                ("Officer Rajesh Verma", "mcd@delhi.gov.in", hash_password("admin123"), "mcd_staff", 0)
            )

        # Check reports count
        cursor.execute("SELECT COUNT(*) as count FROM reports;")
        count = cursor.fetchone()["count"]

        if count == 0:
            create_svg_placeholder("sample_garbage_1.svg", "Overflowing Dumpster", "Block B Market, Connaught Place", "#e11d48")
            create_svg_placeholder("sample_garbage_2.svg", "Plastic & Carton Waste", "Near Central Metro Station, Lajpat Nagar", "#ea580c")
            create_svg_placeholder("sample_garbage_3.svg", "Construction Debris Pile", "Pusa Road Crossing, Karol Bagh", "#d97706")
            create_svg_placeholder("sample_garbage_4.svg", "Roadside Littering Hotspot", "Sector 14 Main Road, Rohini", "#dc2626")
            create_svg_placeholder("sample_garbage_5.svg", "Organic Market Waste", "Press Enclave Marg, Saket", "#0284c7")
            create_svg_placeholder("sample_garbage_6.svg", "Blocked Alleyway Debris", "Main Chowk, Chandni Chowk", "#7c3aed")
            create_svg_placeholder("sample_garbage_7.svg", "Park Perimeter Dump", "Sector 10 DDA Park, Dwarka", "#059669")
            create_svg_placeholder("sample_garbage_8.svg", "Flyover Underpass Waste", "Pocket 1 Junction, Mayur Vihar", "#475569")

            now = datetime.utcnow()
            reports_data = [
                (
                    citizen_id,
                    "/uploads/sample_garbage_1.svg",
                    28.6315,
                    77.2167,
                    "Heavy municipal bin overflow blocking pedestrian sidewalk. Foul odor spreading.",
                    "High",
                    1,
                    101,
                    "Pending",
                    (now - timedelta(hours=3)).isoformat(),
                    (now - timedelta(hours=3)).isoformat(),
                    None
                ),
                (
                    citizen_id,
                    "/uploads/sample_garbage_2.svg",
                    28.5700,
                    77.2400,
                    "Single-use plastic packing and uncollected beverage cartons behind shopping strip.",
                    "Medium",
                    1,
                    102,
                    "In Progress",
                    (now - timedelta(hours=14)).isoformat(),
                    (now - timedelta(hours=2)).isoformat(),
                    None
                ),
                (
                    citizen_id,
                    "/uploads/sample_garbage_3.svg",
                    28.6469,
                    77.1895,
                    "Broken bricks and cement bags dumped late night near pedestrian crossing.",
                    "Critical",
                    0,
                    103,
                    "Pending",
                    (now - timedelta(days=1, hours=2)).isoformat(),
                    (now - timedelta(days=1, hours=2)).isoformat(),
                    None
                ),
                (
                    citizen_id,
                    "/uploads/sample_garbage_4.svg",
                    28.7180,
                    77.1250,
                    "Continuous roadside dumping along vacant residential boundary wall.",
                    "High",
                    1,
                    104,
                    "In Progress",
                    (now - timedelta(days=2)).isoformat(),
                    (now - timedelta(hours=6)).isoformat(),
                    None
                ),
                (
                    citizen_id,
                    "/uploads/sample_garbage_5.svg",
                    28.5245,
                    77.2155,
                    "Vegetable crates and rotting organic leftovers left after weekly haat.",
                    "Medium",
                    1,
                    105,
                    "Cleaned",
                    (now - timedelta(days=3)).isoformat(),
                    (now - timedelta(days=1)).isoformat(),
                    None
                ),
                (
                    citizen_id,
                    "/uploads/sample_garbage_6.svg",
                    28.6562,
                    77.2300,
                    "Narrow passage obstructed with accumulated packaging and dry refuse.",
                    "High",
                    0,
                    101,
                    "Pending",
                    (now - timedelta(hours=8)).isoformat(),
                    (now - timedelta(hours=8)).isoformat(),
                    None
                ),
                (
                    citizen_id,
                    "/uploads/sample_garbage_7.svg",
                    28.5921,
                    77.0460,
                    "Park green belt perimeter cleared and sanitization completed by morning sanitation team.",
                    "Low",
                    1,
                    106,
                    "Cleaned",
                    (now - timedelta(days=4)).isoformat(),
                    (now - timedelta(days=2)).isoformat(),
                    None
                ),
                (
                    citizen_id,
                    "/uploads/sample_garbage_8.svg",
                    28.6080,
                    77.2950,
                    "Underpass pillar base cluttered with discarded promotional banners and paper waste.",
                    "Low",
                    0,
                    107,
                    "Pending",
                    (now - timedelta(hours=22)).isoformat(),
                    (now - timedelta(hours=22)).isoformat(),
                    None
                ),
            ]

            cursor.executemany(
                """
                INSERT INTO reports (
                    user_id, photo_path, latitude, longitude, description,
                    severity, is_verified, cluster_id, status, created_at, updated_at, after_photo_path
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                reports_data
            )
            print("Successfully seeded database with demo users and sample reports.")


if __name__ == "__main__":
    seed_database()

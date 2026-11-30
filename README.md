# Civic Clean AI 🧹🤖

**Civic Clean AI** is a civic cleanliness reporting, deep-learning verification, multi-vehicle routing optimization, and predictive hotspot detection system built for rapid citizen reporting and municipal corporation (MCD) sanitation operations.

---

## 🔥 Module 3 Added: Predictive Hotspot Detection & Risk Forecasting

Module 3 integrates **unsupervised spatial density clustering (DBSCAN)** and **time-series forecasting (Statsmodels Exponential Smoothing)** to predict upcoming garbage accumulation hotspots across city neighborhoods.

### 📊 Synthetic Historical Data Generator (`backend/ml_training/generate_synthetic_reports.py`)
> **Transparency & Dataset Disclosure:**
> High-resolution, geotagged civic complaint time-series data with precise timestamps is not publicly accessible for Indian metropolitan cities. For this hackathon prototype, a synthetic historical dataset is generated with realistic urban dynamics to train and calibrate the clustering and forecasting pipeline:
- **5 Realistic Urban Hotspots (60% of points):**
  - Chandni Chowk Wholesale Market (`28.6562, 77.2300`)
  - Lajpat Nagar Commercial Hub (`28.5700, 77.2400`)
  - Karol Bagh Commercial Interchange (`28.6469, 77.1895`)
  - Rohini Transport Terminal (`28.7180, 77.1250`)
  - Saket Commercial District (`28.5245, 77.2155`)
- **Citywide Background Noise (40% of points):** Randomly scattered across the Delhi NCR bounding box.
- **Weekend Density Bias:** Saturdays and Sundays receive **30% higher complaint frequency** due to market footfall.
- **Severity Skew:** Commercial hubs skew toward `medium` and `large_dump`, whereas scattered city noise skews toward `small_litter`.
- **Saved To:**
  - `backend/ml_training/data/synthetic_historical_reports.csv`
  - SQLite database `reports` table (clearly tagged with `is_synthetic = 1` so as not to pollute real citizen complaints).

Run the generator:
```powershell
python backend/ml_training/generate_synthetic_reports.py --count 650
```

### 🧠 Clustering & Forecasting Service (`backend/services/hotspot_service.py`)
1. **DBSCAN Spatial Clustering (`cluster_reports`):**
   - Uses `sklearn.cluster.DBSCAN` with Haversine distance on spherical coordinates.
   - Configurable constants: `DBSCAN_EPS_KM = 0.75` (~750m urban radius), `DBSCAN_MIN_SAMPLES = 5`.
2. **Time-Series Risk Forecasting (`forecast_cluster_risk`):**
   - Aggregates daily complaint counts per cluster across time.
   - Fits **Statsmodels Simple Exponential Smoothing** (or Prophet fallback) to predict the next 7 days of accumulation.
   - Calculates cluster centroid `(mean_lat, mean_lon)`.
   - Assigns a dynamic risk label:
     - **High Risk (Red):** $\ge 8$ predicted reports or strong upward accumulation trend.
     - **Medium Risk (Orange):** $4 - 7$ predicted reports.
     - **Low Risk (Green):** $< 4$ predicted reports.

### 🔌 API Endpoint Reference
- **`GET /api/hotspots/predict`**:
  - **In-Memory Caching:** Results are cached in memory for **1 hour (3600 seconds)** to prevent redundant heavy clustering computation on every request.
  - **Query Parameter:** `force_refresh=true` (optional) to bypass cache and recompute.
  - **Response Payload:** Returns discovered clusters, centroids, risk tags, 7-day predicted counts, and dominant waste classes.

### 🖥️ Frontend Features (MCD Dashboard)
- **"Predict Hotspots (AI)" Action:** One-click toggle in the action bar.
- **Leaflet Hotspot Overlays ([`MapView.jsx`](file:///C:/Users/kamar%20hussain/.gemini/antigravity/scratch/civic-clean-ai/frontend/src/components/MapView.jsx)):**
  - Semi-transparent circle overlay around each cluster centroid with radius proportional to complaint volume.
  - Color-coded: Red (High Risk), Orange (Medium Risk), Green (Low Risk).
  - Center flame badge with interactive prediction popup.
- **Predictive Hotspots Panel ([`AdminDashboard.jsx`](file:///C:/Users/kamar%20hussain/.gemini/antigravity/scratch/civic-clean-ai/frontend/src/pages/AdminDashboard.jsx)):**
  - Displays risk-sorted cards: *"Area near [centroid coords] — High Risk — 9 reports predicted in next 7 days"*.
  - Includes **"Focus on Map"** button that smoothly flies the Leaflet map directly to that hotspot.

---

## 🚚 Module 2: Priority & Multi-Vehicle Routing Optimization

- **Google OR-Tools VRP Solver:** Dispatches sanitation trucks from any configured MCD depot to visit unresolved reports along the shortest multi-vehicle path.
- **API Endpoint:** `GET /api/routes/optimize?depot_lat=28.6328&depot_lon=77.2197&num_trucks=2`
- **Dashboard Visualization:** Multi-colored dashed polylines, numbered stop pins, and turn-by-turn truck itinerary cards with leg distances.

---

## 🧠 Module 1: MobileNetV2 Deep Learning Verification

- **Backbone:** Pretrained MobileNetV2 (`weights='imagenet'`)
- **4 Classes:** `not_garbage`, `small_litter`, `medium`, `large_dump`
- **Immediate Auto-Verification:** `POST /api/reports` automatically scores images upon citizen submission.
- **On-Demand Verification:** `POST /api/reports/{id}/verify` re-runs inference on demand.

---

## 🏗️ Architecture & Tech Stack

- **Forecasting & Spatial Clustering:** Scikit-Learn (DBSCAN), Statsmodels (Exponential Smoothing / Holt-Winters), NumPy
- **Optimization:** Google OR-Tools 9.15 (`pywrapcp`, `routing_enums_pb2`)
- **Deep Learning / Vision:** TensorFlow 2.21, Keras 3, MobileNetV2, Pillow
- **Frontend:** React 19, React Router v7, Leaflet.js (OpenStreetMap), Lucide Icons, Vite
- **Backend:** Python FastAPI, Pydantic v2
- **Database:** SQLite (thread-safe, foreign keys, migrations)

---

## 📁 Project Structure

```text
civic-clean-ai/
├── backend/
│   ├── ml_training/
│   │   ├── train_verification_model.py     # MobileNetV2 trainer script
│   │   ├── generate_synthetic_reports.py   # Module 3 synthetic historical data generator
│   │   ├── model/
│   │   │   ├── verification_model.h5       # Trained Keras model
│   │   │   └── classes.txt                 # Class index mapping
│   │   └── data/
│   │       └── synthetic_historical_reports.csv # Historical complaints dataset
│   ├── services/
│   │   ├── hotspot_service.py              # DBSCAN clustering & time-series forecasting
│   │   ├── routing_service.py              # Google OR-Tools VRP engine
│   │   ├── verification_service.py         # Cached MobileNetV2 inference engine
│   │   └── README.md
│   ├── routes/
│   │   ├── hotspots.py                     # GET /api/hotspots/predict (1-hour cache)
│   │   ├── routing.py                      # GET /api/routes/optimize
│   │   ├── reports.py                      # POST /api/reports, POST /api/reports/{id}/verify
│   │   └── auth.py                         # POST /api/auth/signup, POST /api/auth/login
│   ├── database.py                         # SQLite connection manager & migrations
│   ├── seed_data.py                        # Realistic demo reports & accounts
│   └── main.py                             # FastAPI app entrypoint
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── MapView.jsx                 # Leaflet map with hotspot circles, route polylines & pins
│   │   │   ├── VerificationBadge.jsx       # AI verification checkmarks & confidence %
│   │   │   └── ReportModal.jsx             # Report inspector
│   │   ├── pages/
│   │   │   ├── AdminDashboard.jsx          # MCD dashboard with hotspots panel & route generation
│   │   │   ├── CitizenHome.jsx             # Citizen landing page
│   │   │   ├── ReportForm.jsx              # Geotagged camera reporting form
│   │   │   ├── MyReports.jsx               # Citizen status tracking
│   │   │   └── Login.jsx                   # Authentication
│   │   └── services/api.js                 # Centralized API client
├── requirements.txt                        # Backend dependencies
└── README.md
```

---

## 🚀 How to Run

### 1. Launch Backend API
```powershell
cd "C:\Users\kamar hussain\.gemini\antigravity\scratch\civic-clean-ai"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
Interactive Swagger API docs: `http://localhost:8000/docs`

### 2. Launch React Frontend
```powershell
cd "C:\Users\kamar hussain\.gemini\antigravity\scratch\civic-clean-ai\frontend"
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 🔑 Demo Credentials

| Role | Email | Password | Pre-loaded Data |
| :--- | :--- | :--- | :--- |
| **Citizen** | `citizen@example.com` | `password123` | Pre-linked to reports across Delhi NCR |
| **MCD Staff** | `mcd@delhi.gov.in` | `admin123` | Full access to MCD Dashboard (`/admin`) |

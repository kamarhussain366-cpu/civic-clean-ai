import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { getPhotoUrl } from "../services/api";

const TRUCK_COLORS = [
  "#2563eb", // Truck 1: Royal Blue
  "#ea580c", // Truck 2: Vibrant Orange
  "#9333ea", // Truck 3: Purple
  "#059669", // Truck 4: Emerald Green
  "#dc2626", // Truck 5: Red
];

// Custom pin icons based on status
const createPinIcon = (status) => {
  const norm = (status || "Pending").toLowerCase();
  let color = "#f59e0b"; // Pending = Amber
  if (norm.includes("progress")) {
    color = "#3b82f6"; // In Progress = Blue
  } else if (norm.includes("clean")) {
    color = "#10b981"; // Cleaned = Green
  }

  const svgHtml = `
    <div style="
      background-color: ${color};
      width: 28px;
      height: 28px;
      border-radius: 50% 50% 50% 0;
      transform: rotate(-45deg);
      border: 2px solid white;
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.3);
      display: flex;
      align-items: center;
      justify-content: center;
    ">
      <div style="
        width: 10px;
        height: 10px;
        background-color: white;
        border-radius: 50%;
        transform: rotate(45deg);
      "></div>
    </div>
  `;

  return L.divIcon({
    className: "custom-leaflet-marker",
    html: svgHtml,
    iconSize: [28, 28],
    iconAnchor: [14, 28],
    popupAnchor: [0, -28],
  });
};

// Depot marker icon
const createDepotIcon = () => {
  const svgHtml = `
    <div style="
      background: linear-gradient(135deg, #1e293b, #0f172a);
      width: 36px;
      height: 36px;
      border-radius: 50%;
      border: 3px solid #facc15;
      box-shadow: 0 4px 10px rgba(0,0,0,0.4);
      display: flex;
      align-items: center;
      justify-content: center;
      color: #facc15;
      font-size: 15px;
      font-weight: 800;
    ">
      HQ
    </div>
  `;
  return L.divIcon({
    className: "depot-leaflet-marker",
    html: svgHtml,
    iconSize: [36, 36],
    iconAnchor: [18, 18],
    popupAnchor: [0, -20],
  });
};

// Numbered stop marker icon
const createStopOrderIcon = (truckIndex, stopNum) => {
  const color = TRUCK_COLORS[truckIndex % TRUCK_COLORS.length];
  const svgHtml = `
    <div style="
      background-color: ${color};
      color: white;
      width: 22px;
      height: 22px;
      border-radius: 50%;
      border: 2px solid white;
      box-shadow: 0 2px 5px rgba(0,0,0,0.3);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 10px;
      font-weight: 800;
      transform: translate(-50%, -50%);
    ">
      ${stopNum}
    </div>
  `;
  return L.divIcon({
    className: "stop-order-marker",
    html: svgHtml,
    iconSize: [22, 22],
    iconAnchor: [0, 0],
  });
};

// Centroid marker for Hotspots
const createHotspotCenterIcon = (risk) => {
  let color = "#ef4444";
  if (risk === "Medium") color = "#f97316";
  if (risk === "Low") color = "#10b981";

  const svgHtml = `
    <div style="
      background-color: ${color};
      color: white;
      width: 26px;
      height: 26px;
      border-radius: 50%;
      border: 2px solid white;
      box-shadow: 0 0 10px ${color};
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 12px;
      font-weight: bold;
    ">
      🔥
    </div>
  `;
  return L.divIcon({
    className: "hotspot-center-marker",
    html: svgHtml,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
    popupAnchor: [0, -14],
  });
};

export default function MapView({
  reports = [],
  onSelectReport,
  routesData = null,
  hotspotsData = null,
  focusLocation = null,
}) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markersLayerRef = useRef(null);
  const routesLayerRef = useRef(null);
  const hotspotsLayerRef = useRef(null);

  useEffect(() => {
    if (!mapContainerRef.current) return;

    // Center on Delhi
    const defaultCenter = [28.6139, 77.2090];
    const defaultZoom = 11;

    if (!mapInstanceRef.current) {
      const map = L.map(mapContainerRef.current).setView(defaultCenter, defaultZoom);

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        maxZoom: 19,
      }).addTo(map);

      markersLayerRef.current = L.layerGroup().addTo(map);
      routesLayerRef.current = L.layerGroup().addTo(map);
      hotspotsLayerRef.current = L.layerGroup().addTo(map);
      mapInstanceRef.current = map;
    }

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, []);

  // Pan to focusLocation if triggered by user click on a hotspot card
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (map && focusLocation && typeof focusLocation.lat === "number") {
      map.flyTo([focusLocation.lat, focusLocation.lon], 14, { animate: true, duration: 1.2 });
    }
  }, [focusLocation]);

  // Update layers when reports, routesData, or hotspotsData change
  useEffect(() => {
    const map = mapInstanceRef.current;
    const markersLayer = markersLayerRef.current;
    const routesLayer = routesLayerRef.current;
    const hotspotsLayer = hotspotsLayerRef.current;
    if (!map || !markersLayer || !routesLayer || !hotspotsLayer) return;

    markersLayer.clearLayers();
    routesLayer.clearLayers();
    hotspotsLayer.clearLayers();

    const bounds = L.latLngBounds([]);

    // 1. Draw individual report markers
    reports.forEach((report) => {
      if (typeof report.latitude !== "number" || typeof report.longitude !== "number") return;

      const marker = L.marker([report.latitude, report.longitude], {
        icon: createPinIcon(report.status),
      });

      const popupContent = document.createElement("div");
      popupContent.className = "map-popup-card";
      popupContent.innerHTML = `
        <div style="font-family: inherit; width: 220px; font-size: 13px;">
          <img src="${getPhotoUrl(report.photo_path)}" style="width: 100%; height: 110px; object-fit: cover; border-radius: 6px; margin-bottom: 8px;" />
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
            <strong style="color: #0f172a;">Report #${report.id}</strong>
            <span style="font-size: 11px; padding: 2px 6px; border-radius: 99px; font-weight: 600; background: #f1f5f9;">${report.status}</span>
          </div>
          <p style="margin: 4px 0 8px 0; color: #475569; font-size: 12px; line-height: 1.3;">
            ${report.description ? report.description.slice(0, 75) + "..." : "No description provided"}
          </p>
          <div style="font-size: 11px; color: #64748b; margin-bottom: 8px;">
            📍 ${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}
          </div>
          <button id="view-report-btn-${report.id}" style="
            width: 100%;
            background: #2563eb;
            color: white;
            border: none;
            padding: 6px 10px;
            border-radius: 6px;
            font-size: 12px;
            font-weight: 500;
            cursor: pointer;
          ">View Details & Manage</button>
        </div>
      `;

      marker.bindPopup(popupContent);

      marker.on("popupopen", () => {
        const btn = document.getElementById(`view-report-btn-${report.id}`);
        if (btn && onSelectReport) {
          btn.onclick = () => onSelectReport(report);
        }
      });

      marker.addTo(markersLayer);
      bounds.extend([report.latitude, report.longitude]);
    });

    // 2. Module 2: Draw Depot and Vehicle Polylines
    if (routesData && routesData.depot) {
      const depotLat = routesData.depot.latitude;
      const depotLon = routesData.depot.longitude;

      const depotMarker = L.marker([depotLat, depotLon], {
        icon: createDepotIcon(),
        zIndexOffset: 1000,
      }).bindPopup(`
        <div style="font-family: inherit; font-size: 13px; padding: 4px;">
          <strong style="color: #0f172a; font-size: 14px;">🏢 MCD Command Depot</strong>
          <p style="margin: 4px 0; color: #64748b;">Fleet Start & Return Hub</p>
          <div style="font-size: 11px; color: #475569;">📍 ${depotLat.toFixed(4)}, ${depotLon.toFixed(4)}</div>
        </div>
      `);
      depotMarker.addTo(routesLayer);
      bounds.extend([depotLat, depotLon]);

      const routesMap = routesData.routes || {};
      Object.entries(routesMap).forEach(([truckKey, truckRoute], truckIdx) => {
        const stops = truckRoute.stops || [];
        if (stops.length === 0) return;

        const color = TRUCK_COLORS[truckIdx % TRUCK_COLORS.length];
        const routePoints = [[depotLat, depotLon]];

        stops.forEach((stop, idx) => {
          routePoints.push([stop.latitude, stop.longitude]);

          const orderMarker = L.marker([stop.latitude, stop.longitude], {
            icon: createStopOrderIcon(truckIdx, idx + 1),
            zIndexOffset: 500,
          });
          orderMarker.addTo(routesLayer);
        });

        routePoints.push([depotLat, depotLon]);

        const polyline = L.polyline(routePoints, {
          color: color,
          weight: 4,
          opacity: 0.85,
          dashArray: "6, 8",
        }).bindPopup(`
          <div style="font-size: 12px; font-weight: 600;">
            🚚 ${truckKey.toUpperCase()}: ${stops.length} stops (${truckRoute.estimated_distance_km} km)
          </div>
        `);

        polyline.addTo(routesLayer);
      });
    }

    // 3. Module 3: Draw Hotspot Zone Overlays (Circles + Centroid markers)
    if (hotspotsData && hotspotsData.length > 0) {
      hotspotsData.forEach((hotspot) => {
        if (typeof hotspot.centroid_lat !== "number" || typeof hotspot.centroid_lon !== "number") return;

        // Radius proportional to report_count (400m to 1400m)
        const radiusMeters = Math.min(1400, Math.max(450, hotspot.report_count * 14));

        let strokeColor = "#ef4444";
        let fillColor = "#fee2e2";
        if (hotspot.risk === "Medium") {
          strokeColor = "#f97316";
          fillColor = "#ffedd5";
        } else if (hotspot.risk === "Low") {
          strokeColor = "#10b981";
          fillColor = "#d1fae5";
        }

        // Draw circle zone
        const circle = L.circle([hotspot.centroid_lat, hotspot.centroid_lon], {
          radius: radiusMeters,
          color: strokeColor,
          fillColor: strokeColor,
          fillOpacity: 0.22,
          weight: 2,
          dashArray: "4, 4",
        });

        const popupHtml = `
          <div style="font-family: inherit; font-size: 13px; min-width: 200px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
              <strong style="font-size: 14px;">🔥 Hotspot Cluster #${hotspot.cluster_id}</strong>
              <span style="font-size: 11px; padding: 2px 7px; border-radius: 99px; font-weight: 700; color: white; background: ${strokeColor};">
                ${hotspot.risk} Risk
              </span>
            </div>
            <div style="margin-bottom: 4px; color: #475569;">
              📍 Centroid: ${hotspot.centroid_lat.toFixed(4)}, ${hotspot.centroid_lon.toFixed(4)}
            </div>
            <div style="display: flex; justify-content: space-between; padding: 4px 0; border-top: 1px solid #e2e8f0; font-size: 12px;">
              <span>Historical Reports:</span>
              <strong>${hotspot.report_count}</strong>
            </div>
            <div style="display: flex; justify-content: space-between; padding: 4px 0; font-size: 12px; color: #b91c1c;">
              <span>Next 7-Day Forecast:</span>
              <strong>${hotspot.predicted_next_7_days} reports</strong>
            </div>
            <div style="display: flex; justify-content: space-between; padding: 4px 0; font-size: 11px; color: #64748b;">
              <span>Trend:</span>
              <span style="text-transform: capitalize; font-weight: 600;">${hotspot.trend || "stable"}</span>
            </div>
          </div>
        `;

        circle.bindPopup(popupHtml);
        circle.addTo(hotspotsLayer);

        // Add centroid marker
        const centerMarker = L.marker([hotspot.centroid_lat, hotspot.centroid_lon], {
          icon: createHotspotCenterIcon(hotspot.risk),
          zIndexOffset: 600,
        }).bindPopup(popupHtml);
        centerMarker.addTo(hotspotsLayer);

        bounds.extend([hotspot.centroid_lat, hotspot.centroid_lon]);
      });
    }

    if (bounds.isValid() && (!focusLocation || typeof focusLocation.lat !== "number")) {
      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 13 });
    }
  }, [reports, routesData, hotspotsData, onSelectReport]);

  return (
    <div className="map-view-container">
      <div className="map-legend">
        <span className="legend-item"><span className="legend-dot dot-pending"></span> Pending</span>
        <span className="legend-item"><span className="legend-dot dot-progress"></span> In Progress</span>
        <span className="legend-item"><span className="legend-dot dot-cleaned"></span> Cleaned</span>

        {routesData && (
          <>
            <span className="legend-divider">|</span>
            <span className="legend-item"><span className="legend-dot dot-depot"></span> Depot (HQ)</span>
            {Object.keys(routesData.routes || {}).map((tk, idx) => (
              <span key={tk} className="legend-item">
                <span
                  className="legend-line"
                  style={{ backgroundColor: TRUCK_COLORS[idx % TRUCK_COLORS.length] }}
                ></span>
                {tk.replace("_", " ").toUpperCase()}
              </span>
            ))}
          </>
        )}

        {hotspotsData && hotspotsData.length > 0 && (
          <>
            <span className="legend-divider">|</span>
            <span className="legend-item"><span className="legend-dot dot-hotspot-high"></span> High Risk Hotspot</span>
            <span className="legend-item"><span className="legend-dot dot-hotspot-med"></span> Medium Risk</span>
          </>
        )}
      </div>
      <div ref={mapContainerRef} className="leaflet-map-element" style={{ width: "100%", height: "100%", minHeight: "450px" }} />
    </div>
  );
}

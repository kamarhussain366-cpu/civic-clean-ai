import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Camera, MapPin, Upload, AlertCircle, CheckCircle, Navigation, Loader2 } from "lucide-react";
import { api } from "../services/api";

export default function ReportForm({ currentUser }) {
  const navigate = useNavigate();

  const [photo, setPhoto] = useState(null);
  const [photoPreview, setPhotoPreview] = useState(null);
  const [latitude, setLatitude] = useState("28.6139");
  const [longitude, setLongitude] = useState("77.2090");
  const [description, setDescription] = useState("");
  const [geoStatus, setGeoStatus] = useState("idle"); // idle, locating, success, error
  const [geoMessage, setGeoMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const handlePhotoChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setPhoto(file);
      setPhotoPreview(URL.createObjectURL(file));
    }
  };

  const handleGetLocation = () => {
    if (!navigator.geolocation) {
      setGeoStatus("error");
      setGeoMessage("Geolocation is not supported by your browser. Please enter coordinates manually.");
      return;
    }

    setGeoStatus("locating");
    setGeoMessage("Acquiring GPS coordinates...");

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLatitude(position.coords.latitude.toFixed(6));
        setLongitude(position.coords.longitude.toFixed(6));
        setGeoStatus("success");
        setGeoMessage(`Location locked (Accuracy: ±${Math.round(position.coords.accuracy)}m)`);
      },
      (error) => {
        setGeoStatus("error");
        setGeoMessage(`Unable to retrieve GPS: ${error.message}. Please use manual entry.`);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage("");

    if (!photo) {
      setErrorMessage("Please capture or select a photo of the garbage site.");
      return;
    }

    const latNum = parseFloat(latitude);
    const lngNum = parseFloat(longitude);
    if (isNaN(latNum) || isNaN(lngNum)) {
      setErrorMessage("Please enter valid decimal coordinates for latitude and longitude.");
      return;
    }

    const userId = currentUser ? currentUser.id : 1; // Fallback to demo citizen if testing guest

    setIsSubmitting(true);
    try {
      const formData = new FormData();
      formData.append("photo", photo);
      formData.append("latitude", latNum);
      formData.append("longitude", lngNum);
      formData.append("user_id", userId);
      if (description) {
        formData.append("description", description);
      }

      await api.submitReport(formData);
      navigate("/my-reports");
    } catch (err) {
      setErrorMessage(err.message || "Failed to submit report. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="report-form-container">
      <div className="form-card">
        <div className="form-header">
          <div className="form-icon-wrap">
            <Camera size={26} />
          </div>
          <h2>Report Civic Garbage Hotspot</h2>
          <p>Provide a photo and exact location so MCD sanitation units can be dispatched.</p>
        </div>

        {errorMessage && (
          <div className="alert-box alert-error">
            <AlertCircle size={18} />
            <span>{errorMessage}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="report-form">
          {/* Photo Upload with Camera / Picker */}
          <div className="form-group">
            <label className="form-label">
              <span>Photo of Garbage Pile *</span>
              <span className="label-helper">Clear daytime photos accelerate MCD dispatch</span>
            </label>

            <div className="upload-dropzone">
              {photoPreview ? (
                <div className="preview-container">
                  <img src={photoPreview} alt="Preview" className="image-preview" />
                  <label htmlFor="photo-file" className="btn-change-photo">
                    <Camera size={16} /> Change Photo
                  </label>
                </div>
              ) : (
                <label htmlFor="photo-file" className="dropzone-label">
                  <div className="dropzone-icon">
                    <Upload size={32} />
                  </div>
                  <div className="dropzone-text">
                    <strong>Click to upload or take a photo</strong>
                    <span>Supports JPG, PNG, WebP from camera or gallery</span>
                  </div>
                </label>
              )}
              <input
                id="photo-file"
                type="file"
                accept="image/*"
                capture="environment"
                onChange={handlePhotoChange}
                style={{ display: "none" }}
              />
            </div>
          </div>

          {/* Location Section */}
          <div className="form-group">
            <div className="location-header-row">
              <label className="form-label mb-0">Geotag Location *</label>
              <button
                type="button"
                onClick={handleGetLocation}
                disabled={geoStatus === "locating"}
                className="btn-locate"
              >
                {geoStatus === "locating" ? (
                  <>
                    <Loader2 size={16} className="spinner" />
                    <span>Detecting GPS...</span>
                  </>
                ) : (
                  <>
                    <Navigation size={16} />
                    <span>Auto-detect via GPS</span>
                  </>
                )}
              </button>
            </div>

            {geoMessage && (
              <div className={`geo-status-msg ${geoStatus}`}>
                {geoStatus === "success" && <CheckCircle size={14} />}
                {geoStatus === "error" && <AlertCircle size={14} />}
                <span>{geoMessage}</span>
              </div>
            )}

            <div className="coords-inputs-row">
              <div className="input-half">
                <label className="sub-label">Latitude</label>
                <input
                  type="text"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  placeholder="e.g. 28.6139"
                  className="text-input"
                  required
                />
              </div>
              <div className="input-half">
                <label className="sub-label">Longitude</label>
                <input
                  type="text"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  placeholder="e.g. 77.2090"
                  className="text-input"
                  required
                />
              </div>
            </div>
            <span className="field-hint">
              Default coordinates set to Delhi center. Click "Auto-detect via GPS" or type exact coordinates.
            </span>
          </div>

          {/* Optional Description */}
          <div className="form-group">
            <label className="form-label">
              <span>Description / Landmark (Optional)</span>
            </label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g., Near metro pillar 142, market dumping area, biomedical or plastic waste detected..."
              className="text-area"
            />
          </div>

          {/* Submit Button */}
          <button
            type="submit"
            disabled={isSubmitting}
            className="btn-submit-report"
          >
            {isSubmitting ? (
              <>
                <Loader2 size={18} className="spinner" />
                <span>Uploading & Registering Report...</span>
              </>
            ) : (
              <>
                <Camera size={18} />
                <span>Submit Garbage Report</span>
              </>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}

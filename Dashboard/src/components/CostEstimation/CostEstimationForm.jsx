import React, { useEffect, useState } from "react";
import "./CostEstimation.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:5000";

// Used until the real limits arrive from /model-info
const DEFAULT_LIMITS = { area: [400, 11890], floors: [1, 6] };

const CostEstimationForm = ({ onResult }) => {
  const [area, setArea] = useState("");
  const [floors, setFloors] = useState("");
  const [location, setLocation] = useState("Urban");
  const [quality, setQuality] = useState("Basic");
  const [constructionType, setConstructionType] = useState("Residential");
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [loading, setLoading] = useState(false);
  const [limits, setLimits] = useState(DEFAULT_LIMITS);

  // Ask the backend what ranges the model was trained on
  useEffect(() => {
    fetch(`${API_URL}/model-info`)
      .then((res) => (res.ok ? res.json() : null))
      .then((info) => {
        if (info && info.input_ranges) {
          setLimits({ area: info.input_ranges.Area, floors: info.input_ranges.Floors });
        }
      })
      .catch(() => {}); // keep the defaults if the backend is not reachable yet
  }, []);

  const validateInputs = () => {
    const newErrors = {};
    const [areaMin, areaMax] = limits.area;
    const [floorsMin, floorsMax] = limits.floors;
    const areaValue = parseFloat(area);
    const floorsValue = Number(floors);

    if (!area || Number.isNaN(areaValue) || areaValue < areaMin || areaValue > areaMax) {
      newErrors.area = `Area must be between ${areaMin} and ${areaMax} sq. ft.`;
    }
    if (!floors || !Number.isInteger(floorsValue) || floorsValue < floorsMin || floorsValue > floorsMax) {
      newErrors.floors = `Floors must be a whole number from ${floorsMin} to ${floorsMax}.`;
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError("");
    if (!validateInputs()) return;

    const payload = {
      area: parseFloat(area),
      floors: parseInt(floors, 10),
      location,
      quality,
      construction_type: constructionType,
    };

    setLoading(true);
    try {
      const response = await fetch(`${API_URL}/predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();

      if (response.ok) {
        onResult(data);
      } else {
        const details = data.details ? ` ${data.details.join(". ")}` : "";
        setSubmitError(`${data.error || "Something went wrong."}${details}`);
        onResult(null);
      }
    } catch (error) {
      console.error("Fetch Error:", error);
      setSubmitError("Could not reach the server. Is the backend running?");
      onResult(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form className="cost-estimation-form" onSubmit={handleSubmit}>
      <label>
        Area (sq. ft.):
        <input
          type="number"
          value={area}
          min={limits.area[0]}
          max={limits.area[1]}
          onChange={(e) => setArea(e.target.value)}
          required
        />
        {errors.area && <span className="error-message">{errors.area}</span>}
      </label>

      <label>
        Floors:
        <input
          type="number"
          value={floors}
          min={limits.floors[0]}
          max={limits.floors[1]}
          onChange={(e) => setFloors(e.target.value)}
          required
        />
        {errors.floors && <span className="error-message">{errors.floors}</span>}
      </label>

      <label>
        Location:
        <select value={location} onChange={(e) => setLocation(e.target.value)} required>
          <option value="Urban">Urban</option>
          <option value="Rural">Rural</option>
        </select>
      </label>

      <label>
        Quality:
        <select value={quality} onChange={(e) => setQuality(e.target.value)} required>
          <option value="Basic">Basic</option>
          <option value="Standard">Standard</option>
          <option value="Premium">Premium</option>
        </select>
      </label>

      <label className="full-width">
        Construction Type:
        <select
          value={constructionType}
          onChange={(e) => setConstructionType(e.target.value)}
          required
        >
          <option value="Residential">Residential</option>
          <option value="Commercial">Commercial</option>
          <option value="Industrial">Industrial</option>
        </select>
      </label>

      {submitError && <span className="error-message full-width">{submitError}</span>}

      <button type="submit" disabled={loading}>
        {loading ? "Calculating..." : "Calculate Cost"}
      </button>
    </form>
  );
};

export default CostEstimationForm;

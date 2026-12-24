import { useRef } from "react";
import PropTypes from "prop-types";
import "./CostEstimation.css";
import CostBreakdownChart from "./CostBreakdownChart";
import html2canvas from "html2canvas";

const inr = (value) => Math.round(value).toLocaleString("en-IN");

const ResultDisplay = ({ result }) => {
  const captureRef = useRef(null);

  const handleDownload = () => {
    const element = captureRef.current;

    html2canvas(element, {
      scale: 2,
      logging: false,
      useCORS: true,
      allowTaint: true,
      backgroundColor: "#ffffff"
    }).then((canvas) => {
      const link = document.createElement("a");
      link.download = `cost-estimation-${new Date().toISOString().slice(0, 10)}.png`;
      link.href = canvas.toDataURL("image/png");
      link.click();
    }).catch((err) => {
      console.error("Error capturing image:", err);
    });
  };

  return (
    <div>
      <div className="download-section">
        <button onClick={handleDownload} className="download-btn">
          Download as Image
        </button>
      </div>

      <div ref={captureRef} className="result-display">
        <h2>Result</h2>
        <p>Estimated Cost: {inr(result.predicted_cost)} INR</p>
        <p>
          Likely range: {inr(result.estimate_low)} to {inr(result.estimate_high)} INR
        </p>
        <p>Rate: about {inr(result.cost_per_sqft)} INR per sq. ft.</p>
        <p className="estimate-disclaimer" role="note">
          {result.disclaimer || "Indicative only, based on synthetic data. Not a quotation."}
        </p>
        <h3>Cost Breakdown (typical shares)</h3>
        {result.contributions && <CostBreakdownChart data={result.contributions} />}
      </div>
    </div>
  );
};

ResultDisplay.propTypes = {
  result: PropTypes.shape({
    predicted_cost: PropTypes.number.isRequired,
    estimate_low: PropTypes.number.isRequired,
    estimate_high: PropTypes.number.isRequired,
    cost_per_sqft: PropTypes.number.isRequired,
    disclaimer: PropTypes.string,
    contributions: PropTypes.objectOf(PropTypes.number),
  }).isRequired,
};

export default ResultDisplay;

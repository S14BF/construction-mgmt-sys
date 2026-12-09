import React, { useState } from 'react';
import CostEstimationForm from './components/CostEstimation/CostEstimationForm';
import ResultDisplay from './components/CostEstimation/ResultDisplay';
import './components/CostEstimation/CostEstimation.css';

const CostEstMain = () => {
  // Holds the whole /predict response (or null before the first estimate)
  const [result, setResult] = useState(null);

  return (
    <div className="app-cost">
      <nav className="navbar-cost">
        <div className="navbar-title">Cost Estimation</div>
        <div className="navbar-links">
          <a href="/home">Home</a>
          <a href="/dashboard">Dashboard</a>
        </div>
      </nav>
      <main className="main-cost">
        <CostEstimationForm onResult={setResult} />
        {result && <ResultDisplay result={result} />}
      </main>
    </div>
  );
};

export default CostEstMain;

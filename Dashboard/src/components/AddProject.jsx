import { useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../api";
import "./addproject.css";

const AddProject = () => {
  const navigate = useNavigate();
  const [formData, setFormData] = useState({
    project_name: "",
    location: "",
    project_type: "",
    sponsor: "",
    budget: "",
    project_area: "",
    start_date: "",
    end_date: "",
  });

  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData((prevData) => ({ ...prevData, [name]: value }));
    setErrors((prevErrors) => ({ ...prevErrors, [name]: "" }));
  };

  const handleFormSubmit = async (e) => {
    e.preventDefault();
    setSubmitError("");
    const newErrors = {};

    if (!formData.project_name.trim()) newErrors.project_name = "Project Name is required";
    else if (formData.project_name.length > 255) newErrors.project_name = "Project Name must be 255 characters or fewer";
    if (!formData.location.trim()) newErrors.location = "Location is required";
    else if (formData.location.length > 255) newErrors.location = "Location must be 255 characters or fewer";
    if (!formData.project_type) newErrors.project_type = "Project Type is required";
    if (!formData.sponsor.trim()) newErrors.sponsor = "Sponsor is required";
    else if (formData.sponsor.length > 255) newErrors.sponsor = "Sponsor must be 255 characters or fewer";
    if (!Number.isFinite(Number(formData.budget)) || Number(formData.budget) <= 0) {
      newErrors.budget = "Budget must be a number greater than 0";
    }
    if (!Number.isFinite(Number(formData.project_area)) || Number(formData.project_area) <= 0) {
      newErrors.project_area = "Project Area must be a number greater than 0";
    }
    if (!formData.start_date) newErrors.start_date = "Start Date is required";
    if (!formData.end_date) newErrors.end_date = "End Date is required";
    else if (
      formData.start_date
      && new Date(formData.start_date) > new Date(formData.end_date)
    ) {
      newErrors.end_date = "End Date must be after Start Date";
    }

    if (Object.keys(newErrors).length > 0) {
      setErrors(newErrors);
      setSubmitError("Please correct the highlighted fields.");
      return;
    }

    setErrors({});
    setSubmitting(true);
    try {
      const { data } = await api.post("/schedule/add_project", formData);
      if (!data.project_id) {
        setSubmitError(data.message || "Project could not be created.");
        return;
      }
      navigate("/schedule");
    } catch (error) {
      setSubmitError(
        error.response?.data?.message
          || error.response?.data?.error
          || "Project could not be created. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="dashboard-container-addp">
      <div className="add-project-card">
        <h2 className="dashboard-title-addp">Add New Project</h2>
        <form onSubmit={handleFormSubmit} className="dashboard-form-addp">
          <div className="form-row">
            <div className="form-group">
              <label className="dashboard-label-addp">Project Name</label>
              <input 
                type="text" 
                name="project_name" 
                value={formData.project_name} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                maxLength={255}
                required
              />
              {errors.project_name && <p className="error-message">{errors.project_name}</p>}
            </div>

            <div className="form-group">
              <label className="dashboard-label-addp">Location</label>
              <input 
                type="text" 
                name="location" 
                value={formData.location} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                maxLength={255}
                required
              />
              {errors.location && <p className="error-message">{errors.location}</p>}
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="dashboard-label-addp">Project Type</label>
              <select 
                name="project_type" 
                value={formData.project_type} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                required
              >
                <option value="">Select Project Type</option>
                <option value="Residential">Residential</option>
                <option value="Commercial">Commercial</option>
                <option value="Industrial">Industrial</option>
                <option value="Infrastructure">Infrastructure</option>
              </select>
              {errors.project_type && <p className="error-message">{errors.project_type}</p>}
            </div>

            <div className="form-group">
              <label className="dashboard-label-addp">Sponsor</label>
              <input 
                type="text" 
                name="sponsor" 
                value={formData.sponsor} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                maxLength={255}
                required
              />
              {errors.sponsor && <p className="error-message">{errors.sponsor}</p>}
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="dashboard-label-addp">Budget (₹)</label>
              <input 
                type="number" 
                name="budget" 
                value={formData.budget} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                min="1"
                required
              />
              {errors.budget && <p className="error-message">{errors.budget}</p>}
            </div>

            <div className="form-group">
              <label className="dashboard-label-addp">Area (sq.m)</label>
              <input 
                type="number" 
                name="project_area" 
                value={formData.project_area} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                min="1"
                required
              />
              {errors.project_area && <p className="error-message">{errors.project_area}</p>}
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="dashboard-label-addp">Start Date</label>
              <input 
                type="date" 
                name="start_date" 
                value={formData.start_date} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                required
              />
              {errors.start_date && <p className="error-message">{errors.start_date}</p>}
            </div>

            <div className="form-group">
              <label className="dashboard-label-addp">End Date</label>
              <input 
                type="date" 
                name="end_date" 
                value={formData.end_date} 
                onChange={handleInputChange}
                className="dashboard-input-addp"
                required
              />
              {errors.end_date && <p className="error-message">{errors.end_date}</p>}
            </div>
          </div>

          {submitError && <p className="error-message" role="alert">{submitError}</p>}
          <div className="form-actions">
            <button type="button" onClick={() => navigate("/schedule")} className="secondary-button">
              Cancel
            </button>
            <button type="submit" className="primary-button" disabled={submitting}>
              {submitting ? "Saving..." : "Save Project"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default AddProject;

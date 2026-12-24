import { useEffect, useState } from "react";
import { useParams, useNavigate, useLocation } from "react-router-dom";
import api from "../api";
import "./editproject.css";

const emptyProject = {
  project_name: "",
  location: "",
  project_type: "",
  sponsor: "",
  budget: "",
  project_area: "",
  start_date: "",
  end_date: "",
};

const EditProject = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const { state } = useLocation();
  const [formData, setFormData] = useState(emptyProject);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (state?.project) {
      setFormData(state.project);
      setLoading(false);
      return undefined;
    }

    let isCurrent = true;
    api.get("/project_details", { params: { project: id } })
      .then(({ data }) => {
        if (isCurrent) setFormData(data);
      })
      .catch((requestError) => {
        if (isCurrent) {
          setError(
            requestError.response?.data?.message
              || requestError.response?.data?.error
              || "Could not load project details."
          );
        }
      })
      .finally(() => {
        if (isCurrent) setLoading(false);
      });
    return () => {
      isCurrent = false;
    };
  }, [id, state]);

  const handleInputChange = (event) => {
    const { name, value } = event.target;
    setFormData((current) => ({ ...current, [name]: value }));
  };

  const handleFormSubmit = async (event) => {
    event.preventDefault();
    setError("");
    if (
      !formData.project_name?.trim()
      || !formData.location?.trim()
      || !formData.project_type?.trim()
      || !formData.sponsor?.trim()
      || !Number.isFinite(Number(formData.budget))
      || Number(formData.budget) <= 0
      || !Number.isFinite(Number(formData.project_area))
      || Number(formData.project_area) <= 0
      || !formData.start_date
      || !formData.end_date
    ) {
      setError("Complete every field with a valid positive budget and area.");
      return;
    }
    if (new Date(formData.end_date) < new Date(formData.start_date)) {
      setError("End date must be on or after the start date.");
      return;
    }

    setSaving(true);
    try {
      await api.put(`/update_project/${id}`, formData);
      navigate(`/schedule/project/${id}`);
    } catch (requestError) {
      setError(
        requestError.response?.data?.message
          || requestError.response?.data?.error
          || "Could not update project. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <p className="loading-state" role="status">Loading project...</p>;
  }

  return (
    <form onSubmit={handleFormSubmit} className="edit-project-form">
      <h2>Edit Project</h2>
      {error && <p className="error-message" role="alert">{error}</p>}
      <label>
        Project Name:
        <input
          type="text"
          name="project_name"
          value={formData.project_name}
          onChange={handleInputChange}
          maxLength={255}
          required
        />
      </label>
      <label>
        Location:
        <input
          type="text"
          name="location"
          value={formData.location}
          onChange={handleInputChange}
          maxLength={255}
          required
        />
      </label>
      <label>
        Project Type:
        <input
          type="text"
          name="project_type"
          value={formData.project_type}
          onChange={handleInputChange}
          maxLength={100}
          required
        />
      </label>
      <label>
        Client:
        <input
          type="text"
          name="sponsor"
          value={formData.sponsor}
          onChange={handleInputChange}
          maxLength={255}
          required
        />
      </label>
      <label>
        Budget:
        <input
          type="number"
          name="budget"
          value={formData.budget}
          onChange={handleInputChange}
          min="0.01"
          step="0.01"
          required
        />
      </label>
      <label>
        Area (sq.m):
        <input
          type="number"
          name="project_area"
          value={formData.project_area}
          onChange={handleInputChange}
          min="0.01"
          step="0.01"
          required
        />
      </label>
      <label>
        Start Date:
        <input
          type="date"
          name="start_date"
          value={formData.start_date}
          onChange={handleInputChange}
          required
        />
      </label>
      <label>
        End Date:
        <input
          type="date"
          name="end_date"
          value={formData.end_date}
          onChange={handleInputChange}
          required
        />
      </label>
      <button type="submit" disabled={saving}>
        {saving ? "Saving..." : "Save Changes"}
      </button>
      <button
        type="button"
        disabled={saving}
        onClick={() => navigate(`/schedule/project/${id}`)}
      >
        Cancel
      </button>
    </form>
  );
};

export default EditProject;

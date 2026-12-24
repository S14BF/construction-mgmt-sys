import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../api";
import { useAuth } from "../auth/AuthContext";
import "./CompanySettings.css";

const requestError = (error) =>
  error.response?.data?.error || "The request could not be completed.";

export default function CompanySettings() {
  const navigate = useNavigate();
  const { updateCompanyProfile, clearSession } = useAuth();
  const [profile, setProfile] = useState({ name: "", logo_url: "" });
  const [templates, setTemplates] = useState([]);
  const [newTemplate, setNewTemplate] = useState({ task_name: "", phase: "" });
  const [confirmation, setConfirmation] = useState("");
  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingTemplate, setSavingTemplate] = useState(false);
  const [deletingCompany, setDeletingCompany] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    Promise.all([api.get("/company/profile"), api.get("/task-templates")])
      .then(([profileResponse, templateResponse]) => {
        setProfile(profileResponse.data);
        setTemplates(templateResponse.data);
      })
      .catch((requestFailure) => setError(requestError(requestFailure)))
      .finally(() => setLoading(false));
  }, []);

  const saveProfile = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");
    setSavingProfile(true);
    try {
      const { data } = await api.put("/company/profile", profile);
      setProfile(data);
      updateCompanyProfile(data);
      setSuccess("Company profile saved.");
    } catch (requestFailure) {
      setError(requestError(requestFailure));
    } finally {
      setSavingProfile(false);
    }
  };

  const addTemplate = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");
    setSavingTemplate(true);
    try {
      const { data } = await api.post("/task-templates", newTemplate);
      setTemplates((current) => [...current, data]);
      setNewTemplate({ task_name: "", phase: "" });
      setSuccess("Task template added.");
    } catch (requestFailure) {
      setError(requestError(requestFailure));
    } finally {
      setSavingTemplate(false);
    }
  };

  const updateTemplateField = (templateId, field, value) => {
    setTemplates((current) => current.map((template) => (
      template.task_template_id === templateId
        ? { ...template, [field]: value }
        : template
    )));
  };

  const saveTemplate = async (template) => {
    setError("");
    setSuccess("");
    try {
      const { data } = await api.put(
        `/task-templates/${template.task_template_id}`,
        { task_name: template.task_name, phase: template.phase }
      );
      setTemplates((current) => current.map((item) => (
        item.task_template_id === data.task_template_id ? data : item
      )));
      setSuccess("Task template saved.");
    } catch (requestFailure) {
      setError(requestError(requestFailure));
    }
  };

  const deleteTemplate = async (templateId) => {
    setError("");
    setSuccess("");
    try {
      await api.delete(`/task-templates/${templateId}`);
      setTemplates((current) => current.filter(
        (template) => template.task_template_id !== templateId
      ));
      setSuccess("Task template deleted.");
    } catch (requestFailure) {
      setError(requestError(requestFailure));
    }
  };

  const deleteCompany = async () => {
    setError("");
    setSuccess("");
    setDeletingCompany(true);
    try {
      await api.delete("/company/data", { data: { confirmation } });
      clearSession();
      navigate("/company-deleted", { replace: true });
    } catch (requestFailure) {
      setError(requestError(requestFailure));
      setDeletingCompany(false);
    }
  };

  if (loading) {
    return <p className="settings-loading" role="status">Loading company settings...</p>;
  }

  return (
    <main className="company-settings-page">
      <header className="settings-header">
        <Link to="/dashboard">← Dashboard</Link>
        <h1>Company settings</h1>
      </header>

      {error && <p className="settings-message error" role="alert">{error}</p>}
      {success && <p className="settings-message success" role="status">{success}</p>}

      <section className="settings-card">
        <h2>Company profile</h2>
        <form onSubmit={saveProfile}>
          <label>
            Company name
            <input
              value={profile.name}
              onChange={(event) => setProfile({ ...profile, name: event.target.value })}
              maxLength={255}
              required
            />
          </label>
          <label>
            Logo image URL (HTTPS)
            <input
              type="url"
              value={profile.logo_url || ""}
              onChange={(event) => setProfile({ ...profile, logo_url: event.target.value })}
              pattern="https://.+"
              placeholder="https://example.com/logo.png"
            />
          </label>
          {profile.logo_url && (
            <img
              className="company-logo-preview"
              src={profile.logo_url}
              alt={`${profile.name} logo preview`}
              referrerPolicy="no-referrer"
              onError={(event) => { event.currentTarget.hidden = true; }}
            />
          )}
          <button type="submit" disabled={savingProfile}>
            {savingProfile ? "Saving..." : "Save company profile"}
          </button>
        </form>
      </section>

      <section className="settings-card">
        <h2>Default task templates</h2>
        <p>These tasks are copied to each new project. Changes do not alter existing projects.</p>
        {templates.length === 0 ? (
          <p className="settings-empty">No templates yet. Add a task template below.</p>
        ) : (
          <div className="template-list">
            {templates.map((template) => (
              <div className="template-row" key={template.task_template_id}>
                <label>
                  Task
                  <input
                    value={template.task_name}
                    onChange={(event) => updateTemplateField(
                      template.task_template_id, "task_name", event.target.value
                    )}
                    maxLength={255}
                    required
                  />
                </label>
                <label>
                  Phase
                  <input
                    value={template.phase}
                    onChange={(event) => updateTemplateField(
                      template.task_template_id, "phase", event.target.value
                    )}
                    maxLength={255}
                    required
                  />
                </label>
                <button type="button" onClick={() => saveTemplate(template)}>
                  Save
                </button>
                <button
                  className="secondary"
                  type="button"
                  onClick={() => deleteTemplate(template.task_template_id)}
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        )}

        <form className="new-template-form" onSubmit={addTemplate}>
          <label>
            New task
            <input
              value={newTemplate.task_name}
              onChange={(event) => setNewTemplate({
                ...newTemplate, task_name: event.target.value,
              })}
              maxLength={255}
              required
            />
          </label>
          <label>
            Phase
            <input
              value={newTemplate.phase}
              onChange={(event) => setNewTemplate({
                ...newTemplate, phase: event.target.value,
              })}
              maxLength={255}
              required
            />
          </label>
          <button type="submit" disabled={savingTemplate}>
            {savingTemplate ? "Adding..." : "Add template"}
          </button>
        </form>
      </section>

      <section className="settings-card company-danger-zone">
        <h2>Delete company data</h2>
        <p>
          This permanently removes the company and its active accounts, projects,
          schedules, task templates, document records, and stored project files.
          Backups or retained file versions may persist until their retention
          periods expire.
        </p>
        <label htmlFor="delete-company-confirmation">
          Type <strong>{profile.name}</strong> to confirm
          <input
            id="delete-company-confirmation"
            value={confirmation}
            onChange={(event) => setConfirmation(event.target.value)}
            autoComplete="off"
          />
        </label>
        <button
          className="delete-company-button"
          type="button"
          disabled={deletingCompany || confirmation !== profile.name}
          onClick={deleteCompany}
        >
          {deletingCompany ? "Deleting company data..." : "Delete company and data"}
        </button>
      </section>
    </main>
  );
}

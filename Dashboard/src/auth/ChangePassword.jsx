import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";
import "../LoginPage.css";

export default function ChangePassword() {
  const [form, setForm] = useState({
    current_password: "",
    new_password: "",
    confirmation: "",
  });
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");
    if (form.new_password !== form.confirmation) {
      setError("New passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/auth/change-password", {
        current_password: form.current_password,
        new_password: form.new_password,
      });
      setForm({ current_password: "", new_password: "", confirmation: "" });
      setSuccess("Password changed. Your other sessions have been signed out.");
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Could not change password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-div">
      <div className="login-container auth-container">
        <div className="login-box">
          <div className="login-left">
            <h1 className="login-title">Change password</h1>
            <form onSubmit={submit} className="login-form">
              <div className="form-group">
                <label htmlFor="current_password" className="form-label">Current password</label>
                <input
                  id="current_password"
                  type="password"
                  className="form-input"
                  autoComplete="current-password"
                  value={form.current_password}
                  onChange={(event) => setForm({ ...form, current_password: event.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="new_password" className="form-label">New password (12 characters minimum)</label>
                <input
                  id="new_password"
                  type="password"
                  className="form-input"
                  autoComplete="new-password"
                  minLength={12}
                  maxLength={128}
                  value={form.new_password}
                  onChange={(event) => setForm({ ...form, new_password: event.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="confirmation" className="form-label">Confirm new password</label>
                <input
                  id="confirmation"
                  type="password"
                  className="form-input"
                  autoComplete="new-password"
                  minLength={12}
                  maxLength={128}
                  value={form.confirmation}
                  onChange={(event) => setForm({ ...form, confirmation: event.target.value })}
                  required
                />
              </div>
              {error && <p className="error-message" role="alert">{error}</p>}
              {success && <p role="status">{success}</p>}
              <button type="submit" className="login-button" disabled={submitting}>
                {submitting ? "Updating..." : "Update password"}
              </button>
              <p className="auth-page-link"><Link to="/dashboard">Back to dashboard</Link></p>
            </form>
          </div>
          <div className="login-right"></div>
        </div>
      </div>
    </div>
  );
}

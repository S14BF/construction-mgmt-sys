import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";
import "../LoginPage.css";

export default function RegisterCompany() {
  const navigate = useNavigate();
  const { registerCompany } = useAuth();
  const [form, setForm] = useState({
    company_name: "",
    full_name: "",
    email: "",
    password: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const update = (event) => {
    setForm({ ...form, [event.target.name]: event.target.value });
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await registerCompany(form);
      navigate("/dashboard", { replace: true });
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Could not register company.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-div">
      <div className="login-container auth-container">
        <div className="login-box">
          <div className="login-left">
            <h1 className="login-title">Register your company</h1>
            <form onSubmit={submit} className="login-form">
              <div className="form-group">
                <label htmlFor="company_name" className="form-label">Company name</label>
                <input
                  id="company_name"
                  name="company_name"
                  className="form-input"
                  value={form.company_name}
                  onChange={update}
                  maxLength={255}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="full_name" className="form-label">Your name</label>
                <input
                  id="full_name"
                  name="full_name"
                  className="form-input"
                  autoComplete="name"
                  value={form.full_name}
                  onChange={update}
                  maxLength={255}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="email" className="form-label">Email</label>
                <input
                  id="email"
                  name="email"
                  type="email"
                  className="form-input"
                  autoComplete="email"
                  value={form.email}
                  onChange={update}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="password" className="form-label">Password (12 characters minimum)</label>
                <input
                  id="password"
                  name="password"
                  type="password"
                  className="form-input"
                  autoComplete="new-password"
                  value={form.password}
                  onChange={update}
                  minLength={12}
                  maxLength={128}
                  required
                />
              </div>
              {error && <p className="error-message" role="alert">{error}</p>}
              <button type="submit" className="login-button" disabled={submitting}>
                {submitting ? "Creating account..." : "Create Owner account"}
              </button>
              <p className="auth-page-link">
                Already registered? <Link to="/login">Sign in</Link>
              </p>
              <p className="auth-page-link">
                <Link to="/privacy">Privacy</Link> · <Link to="/terms">Terms</Link>
              </p>
            </form>
          </div>
          <div className="login-right"></div>
        </div>
      </div>
    </div>
  );
}

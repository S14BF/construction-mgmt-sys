import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "./AuthContext";
import "../LoginPage.css";

export default function AcceptInvite() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { acceptInvite } = useAuth();
  const [form, setForm] = useState({ full_name: "", password: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const token = searchParams.get("token") || "";

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await acceptInvite({ ...form, token });
      navigate("/dashboard", { replace: true });
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Could not accept invitation.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-div">
      <div className="login-container auth-container">
        <div className="login-box">
          <div className="login-left">
            <h1 className="login-title">Accept invitation</h1>
            {!token ? (
              <p className="error-message" role="alert">This invitation link is missing its token.</p>
            ) : (
              <form onSubmit={submit} className="login-form">
                <div className="form-group">
                  <label htmlFor="full_name" className="form-label">Your name</label>
                  <input
                    id="full_name"
                    className="form-input"
                    autoComplete="name"
                    maxLength={255}
                    value={form.full_name}
                    onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="password" className="form-label">Password (12 characters minimum)</label>
                  <input
                    id="password"
                    type="password"
                    className="form-input"
                    autoComplete="new-password"
                    minLength={12}
                    maxLength={128}
                    value={form.password}
                    onChange={(event) => setForm({ ...form, password: event.target.value })}
                    required
                  />
                </div>
                {error && <p className="error-message" role="alert">{error}</p>}
                <button type="submit" className="login-button" disabled={submitting}>
                  {submitting ? "Joining..." : "Join company"}
                </button>
              </form>
            )}
            <p className="auth-page-link"><Link to="/login">Back to sign in</Link></p>
          </div>
          <div className="login-right"></div>
        </div>
      </div>
    </div>
  );
}

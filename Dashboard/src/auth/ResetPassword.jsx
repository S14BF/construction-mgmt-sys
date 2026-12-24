import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../api";
import "../LoginPage.css";

export default function ResetPassword() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [complete, setComplete] = useState(false);
  const token = searchParams.get("token") || "";

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    if (!token) {
      setError("This password reset link is missing its token.");
      return;
    }
    if (password !== confirmation) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/auth/password-reset", { token, password });
      setComplete(true);
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Could not reset password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-div">
      <div className="login-container auth-container">
        <div className="login-box">
          <div className="login-left">
            <h1 className="login-title">Reset password</h1>
            {complete ? (
              <>
                <p>Your password has been changed.</p>
                <button
                  type="button"
                  className="login-button"
                  onClick={() => navigate("/login", { replace: true })}
                >
                  Sign in
                </button>
              </>
            ) : (
              <form onSubmit={submit} className="login-form">
                <div className="form-group">
                  <label htmlFor="password" className="form-label">New password</label>
                  <input
                    id="password"
                    type="password"
                    className="form-input"
                    autoComplete="new-password"
                    minLength={12}
                    maxLength={128}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="confirmation" className="form-label">Confirm password</label>
                  <input
                    id="confirmation"
                    type="password"
                    className="form-input"
                    autoComplete="new-password"
                    minLength={12}
                    maxLength={128}
                    value={confirmation}
                    onChange={(event) => setConfirmation(event.target.value)}
                    required
                  />
                </div>
                {error && <p className="error-message" role="alert">{error}</p>}
                <button type="submit" className="login-button" disabled={submitting}>
                  {submitting ? "Updating..." : "Update password"}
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

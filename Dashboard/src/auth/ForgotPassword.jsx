import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";
import "../LoginPage.css";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await api.post("/auth/password-reset/request", { email });
      setSubmitted(true);
    } catch (requestError) {
      setError(
        requestError.response?.data?.error ||
          "Could not request a password reset. Try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-div">
      <div className="login-container auth-container">
        <div className="login-box">
          <div className="login-left">
            <h1 className="login-title">Forgot password?</h1>
            {submitted ? (
              <p role="status">
                If an account exists for that email, password reset instructions
                will be sent.
              </p>
            ) : (
              <form onSubmit={submit} className="login-form">
                <p>Enter your account email and we’ll send a password reset link.</p>
                <div className="form-group">
                  <label htmlFor="email" className="form-label">Email</label>
                  <input
                    id="email"
                    type="email"
                    className="form-input"
                    autoComplete="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    maxLength={254}
                    required
                  />
                </div>
                {error && <p className="error-message" role="alert">{error}</p>}
                <button type="submit" className="login-button" disabled={submitting}>
                  {submitting ? "Sending..." : "Send reset link"}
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

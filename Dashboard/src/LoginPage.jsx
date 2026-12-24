import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import "./LoginPage.css";

const LoginPage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, authError } = useAuth();
  const [credentials, setCredentials] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (event) => {
    setCredentials({ ...credentials, [event.target.name]: event.target.value });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(credentials);
      navigate(location.state?.from || "/dashboard", { replace: true });
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Could not sign in. Try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-div">
      <div className="login-container">
        <Link to="/" className="home-icon" aria-label="Home">
          <i className="fas fa-home"></i>
        </Link>
        <div className="login-box">
          <div className="login-left">
            <h1 className="login-title">Sign in</h1>
            <form onSubmit={handleSubmit} className="login-form">
              <div className="form-group">
                <label htmlFor="email" className="form-label">Email:</label>
                <input
                  type="email"
                  id="email"
                  name="email"
                  autoComplete="username"
                  placeholder="Enter your email"
                  value={credentials.email}
                  onChange={handleChange}
                  className="form-input"
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="password" className="form-label">Password:</label>
                <input
                  type="password"
                  id="password"
                  name="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={credentials.password}
                  onChange={handleChange}
                  className="form-input"
                  required
                />
                <p className="auth-page-link">
                  <Link to="/forgot-password">Forgot password?</Link>
                </p>
              </div>
              {(error || authError) && (
                <p className="error-message" role="alert">{error || authError}</p>
              )}
              <button type="submit" className="login-button" disabled={submitting}>
                {submitting ? "Signing in..." : "Sign in"}
              </button>
              <p className="auth-page-link">
                New to Ease My Construction? <Link to="/register">Register your company</Link>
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
};

export default LoginPage;

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import PropTypes from "prop-types";
import api from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState("");

  useEffect(() => {
    api.get("/auth/me")
      .then(({ data }) => setUser(data.user))
      .catch((error) => {
        if (error.response?.status !== 401) {
          setAuthError("Could not verify your session. Try reloading the page.");
        }
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (credentials) => {
    const { data } = await api.post("/auth/login", credentials);
    setUser(data.user);
    setAuthError("");
  };

  const registerCompany = async (details) => {
    const { data } = await api.post("/auth/register", details);
    setUser(data.user);
    setAuthError("");
  };

  const acceptInvite = async (details) => {
    const { data } = await api.post("/auth/invites/accept", details);
    setUser(data.user);
    setAuthError("");
  };

  const logout = async () => {
    await api.post("/auth/logout");
    setUser(null);
  };

  const updateCompanyProfile = (company) => {
    setUser((current) => current ? { ...current, company } : current);
  };

  const clearSession = () => setUser(null);

  const value = useMemo(
    () => ({
      user,
      loading,
      authError,
      login,
      registerCompany,
      acceptInvite,
      logout,
      updateCompanyProfile,
      clearSession,
    }),
    [user, loading, authError]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

AuthProvider.propTypes = {
  children: PropTypes.node.isRequired,
};

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}

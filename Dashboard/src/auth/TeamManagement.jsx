import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";
import { useAuth } from "./AuthContext";
import "./team-management.css";

export default function TeamManagement() {
  const { user } = useAuth();
  const [members, setMembers] = useState([]);
  const [form, setForm] = useState({ email: "", role: "Architect" });
  const [invite, setInvite] = useState(null);
  const [resetLinks, setResetLinks] = useState({});
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api.get("/auth/team")
      .then(({ data }) => setMembers(data))
      .catch((requestError) => {
        setError(requestError.response?.data?.error || "Could not load team members.");
      })
      .finally(() => setLoading(false));
  }, []);

  const createInvite = async (event) => {
    event.preventDefault();
    setError("");
    setInvite(null);
    setSubmitting(true);
    try {
      const { data } = await api.post("/auth/invites", form);
      setInvite(data);
      setForm({ ...form, email: "" });
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Could not create invitation.");
    } finally {
      setSubmitting(false);
    }
  };

  const createResetLink = async (memberId) => {
    setError("");
    try {
      const { data } = await api.post(`/auth/users/${memberId}/password-reset`);
      setResetLinks((previous) => ({ ...previous, [memberId]: data.reset_url }));
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Could not create reset link.");
    }
  };

  const shareLinks = (url, email, subject) => {
    const body = encodeURIComponent(`Use this secure link: ${url}`);
    const message = encodeURIComponent(`Join ${user.company.name}: ${url}`);
    return (
      <div className="share-actions">
        <a href={`mailto:${encodeURIComponent(email)}?subject=${encodeURIComponent(subject)}&body=${body}`}>
          Email link
        </a>
        <a
          href={`https://wa.me/?text=${message}`}
          target="_blank"
          rel="noopener noreferrer"
        >
          Share on WhatsApp
        </a>
      </div>
    );
  };

  return (
    <main className="team-page">
      <header className="team-header">
        <div>
          <Link to="/dashboard">← Dashboard</Link>
          <h1>Team at {user.company.name}</h1>
          <p>Invite Architects and Sales teammates. Invitation links expire in 7 days.</p>
        </div>
      </header>

      {error && <p className="team-error" role="alert">{error}</p>}

      <section className="team-card">
        <h2>Invite a teammate</h2>
        <form className="invite-form" onSubmit={createInvite}>
          <label>
            Email
            <input
              type="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
              autoComplete="email"
              required
            />
          </label>
          <label>
            Role
            <select
              value={form.role}
              onChange={(event) => setForm({ ...form, role: event.target.value })}
            >
              <option value="Architect">Architect</option>
              <option value="Sales">Sales</option>
            </select>
          </label>
          <button type="submit" disabled={submitting}>
            {submitting ? "Creating link..." : "Create invitation link"}
          </button>
        </form>
        {invite && (
          <div className="share-link" role="status">
            <p>Invite for {invite.email} ({invite.role}) expires {new Date(invite.expires_at).toLocaleString()}.</p>
            <input aria-label="Invitation link" readOnly value={invite.invite_url} />
            {shareLinks(invite.invite_url, invite.email, `Join ${user.company.name}`)}
          </div>
        )}
      </section>

      <section className="team-card">
        <h2>Company team</h2>
        {loading ? (
          <p role="status">Loading team...</p>
        ) : members.length === 0 ? (
          <p>No team members yet.</p>
        ) : (
          <div className="team-members">
            {members.map((member) => (
              <article className="team-member" key={member.id}>
                <div>
                  <h3>{member.full_name}</h3>
                  <p>{member.email} · {member.role}</p>
                </div>
                {member.role !== "Owner" && (
                  <div>
                    <button type="button" onClick={() => createResetLink(member.id)}>
                      Generate password reset link
                    </button>
                    {resetLinks[member.id] && (
                      <div className="share-link">
                        <input
                          aria-label={`Password reset link for ${member.email}`}
                          readOnly
                          value={resetLinks[member.id]}
                        />
                        {shareLinks(
                          resetLinks[member.id],
                          member.email,
                          `Reset password for ${user.company.name}`
                        )}
                      </div>
                    )}
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

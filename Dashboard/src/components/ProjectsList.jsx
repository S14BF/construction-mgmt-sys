import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import api from "../api";
import { useAuth } from "../auth/AuthContext";
import "./projectlist.css"; // Import CSS for styling

const ProjectsList = () => {
  const [projects, setProjects] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();
  const { user } = useAuth();

  useEffect(() => {
    let isCurrent = true;
    api.get("/projects_list")
      .then(({ data }) => {
        if (isCurrent) setProjects(data);
      })
      .catch((requestError) => {
        if (isCurrent) {
          setError(
            requestError.response?.data?.message
              || requestError.response?.data?.error
              || "Could not load projects. Please try again."
          );
        }
      })
      .finally(() => {
        if (isCurrent) setLoading(false);
      });
    return () => {
      isCurrent = false;
    };
  }, []);

  const handleDelete = async (projectId) => {
    if (!window.confirm("Are you sure you want to delete this project?")) return;
    setError("");
    try {
      await api.delete(`/delete_project/${projectId}`);
      setProjects((current) => current.filter((project) => project.project_id !== projectId));
    } catch (requestError) {
      setError(
        requestError.response?.data?.message
          || requestError.response?.data?.error
          || "Could not delete project. Please try again."
      );
    }
  };

  return (
    <div className="projects-container">
      {/* Navbar */}
      <nav className="navbar-project">
  <h1 className="navbar-title-project">Project List</h1>
  <div className="nav-links">
    <button className="nav-button" onClick={() => navigate("/home")}>
      Home
    </button>
    <button className="nav-button" onClick={() => navigate("/dashboard")}>
      Dashboard
    </button>
  </div>
</nav>
      {/* Page Content */}
      
      {error && <p className="error">{error}</p>}

      {loading ? (
        <p role="status">Loading projects...</p>
      ) : projects.length === 0 ? (
        <p className="empty-projects">No projects yet. Add a project to get started.</p>
      ) : (
        <div className="projects-list">
        {projects.map((project) => (
          <div key={project.project_id} className="project-card">
            <h2>{project.project_name}</h2>
            <p><strong>Location:</strong> {project.location}</p>
            <div className="project-buttons">
              <button onClick={() => navigate(`/schedule/project/${project.project_id}`)}>
                Project Details
              </button>
              {user.role === "Owner" && (
                <button className="delete-button" onClick={() => handleDelete(project.project_id)}>
                  Delete Project
                </button>
              )}
            </div>
          </div>
        ))}

        </div>
      )}

      {user.role === "Owner" && (
        <div className="project-card new-project-card">
          <h2>Add New Project</h2>
          <div className="project-buttons">
            <button onClick={() => navigate("/schedule/add_project")}>Add Project</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default ProjectsList;

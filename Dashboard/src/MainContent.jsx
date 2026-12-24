import { Navigate, Routes, Route, useParams } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import ProjectsList from "./components/ProjectsList";
import ProjectDetails from "./components/ProjectDetails";
import ProjectStatus from "./components/ProjectStatus";
import EditProject from "./components/EditProject";
import AddProject from "./components/AddProject";

const MainContent = () => {
  const { user } = useAuth();
  const isOwner = user.role === "Owner";
  return (
    <Routes>
      <Route path="/" element={<ProjectsList />} />
      <Route path="add_project" element={isOwner ? <AddProject /> : <Navigate to="/schedule" replace />} />
      <Route path="project/:id" element={<ProjectDetails />} />
      <Route path="edit-project/:id" element={isOwner ? <EditProject /> : <Navigate to="/schedule" replace />} />
      <Route path="project-status/:id" element={isOwner ? <ProjectStatusWrapper /> : <Navigate to="/schedule" replace />} />
    </Routes>
  );
};

const ProjectStatusWrapper = () => {
  const { id: projectId } = useParams();
  return <ProjectStatus projectId={projectId} />;
};

export default MainContent;

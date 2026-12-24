import { BrowserRouter as Router, Route, Routes } from "react-router-dom";
import Dashboard from "./components/homepage/Dashboard";
import Body from "./components/homepage/Body";
import Navbar from "./components/homepage/NavBar";
import Documents from "./components/Documents";
import LoginPage from "./LoginPage";
import MainContent from "./MainContent";
import CostEstMain from "./CostEstMain";
import CompanySettings from "./components/CompanySettings";
import Chatbot from "./components/Chatbot/Chatbot";
import Gallery from "./components/homepage/Gallery";
import Meetings from "./components/schedule_meeting/Meetings";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import AcceptInvite from "./auth/AcceptInvite";
import ChangePassword from "./auth/ChangePassword";
import ForgotPassword from "./auth/ForgotPassword";
import {
  CompanyDeletionComplete,
  PrivacyPolicy,
  TermsOfService,
} from "./LegalPages";
import ProtectedRoute from "./auth/ProtectedRoute";
import RegisterCompany from "./auth/RegisterCompany";
import ResetPassword from "./auth/ResetPassword";
import TeamManagement from "./auth/TeamManagement";

function AppRoutes() {
  const { user } = useAuth();
  return (
    <>
      <Routes>
        <Route path="/" element={<><Navbar /><Body /></>} />
        <Route path="/home" element={<><Navbar /><Body /></>} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterCompany />} />
        <Route path="/accept-invite" element={<AcceptInvite />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/privacy" element={<PrivacyPolicy />} />
        <Route path="/terms" element={<TermsOfService />} />
        <Route path="/company-deleted" element={<CompanyDeletionComplete />} />
        <Route path="/gallery" element={<Gallery />} />

        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/meetings" element={<Meetings />} />
          <Route path="/schedule/*" element={<MainContent />} />
          <Route path="/document" element={<Documents />} />
          <Route path="/account/password" element={<ChangePassword />} />
        </Route>
        <Route element={<ProtectedRoute roles={["Owner"]} />}>
          <Route path="/cost" element={<CostEstMain />} />
          <Route path="/team" element={<TeamManagement />} />
          <Route path="/company/settings" element={<CompanySettings />} />
        </Route>
      </Routes>
      {user?.role === "Owner" && <Chatbot />}
    </>
  );
}

function App() {
  return (
    <Router>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </Router>
  );
}

export default App;

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  FaBell,
  FaCalendarAlt,
  FaDollarSign,
  FaFileAlt,
  FaHardHat,
  FaHandshake,
  FaSlidersH,
} from "react-icons/fa";
import { Calendar, momentLocalizer } from "react-big-calendar";
import moment from "moment";
import api from "../../api";
import { useAuth } from "../../auth/AuthContext";
import "react-big-calendar/lib/css/react-big-calendar.css";
import DashboardNavbar from "./DashboardNavbar";
import "./Dashboard.css";

const localizer = momentLocalizer(moment);

const errorMessage = (error, fallback) =>
  error.response?.data?.error || fallback;

const Dashboard = () => {
  const { user } = useAuth();
  const [company, setCompany] = useState(user.company);
  const [projects, setProjects] = useState([]);
  const [meetings, setMeetings] = useState([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState({
    company: true,
    projects: true,
    meetings: true,
    notifications: user.role === "Owner",
  });

  useEffect(() => {
    let isCurrent = true;
    const load = (key, promise, apply, fallback) => {
      promise
        .then(({ data }) => {
          if (!isCurrent) return;
          apply(data);
          setErrors((current) => ({ ...current, [key]: "" }));
        })
        .catch((error) => {
          if (isCurrent) {
            setErrors((current) => ({
              ...current,
              [key]: errorMessage(error, fallback),
            }));
          }
        })
        .finally(() => {
          if (isCurrent) setLoading((current) => ({ ...current, [key]: false }));
        });
    };

    load(
      "company",
      api.get("/company/profile"),
      setCompany,
      "Could not load the company profile."
    );
    load(
      "projects",
      api.get("/projects_list"),
      setProjects,
      "Could not load projects."
    );
    load(
      "meetings",
      api.get("/meetings"),
      setMeetings,
      "Could not load meetings."
    );
    if (user.role === "Owner") {
      load(
        "notifications",
        api.get("/notifications"),
        (items) => setUnreadNotifications(items.filter((item) => !item.read).length),
        "Could not load notifications."
      );
    }

    return () => {
      isCurrent = false;
    };
  }, [user.role]);

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const ongoingProjectsCount = projects.filter((project) => {
    if (!project.end_date) return false;
    const [year, month, day] = project.end_date.split("-").map(Number);
    return new Date(year, month - 1, day) >= today;
  }).length;

  const now = new Date();
  const inFifteenDays = new Date(now);
  inFifteenDays.setDate(inFifteenDays.getDate() + 15);
  const upcomingMeetingsCount = meetings.filter((meeting) => {
    const meetingDate = new Date(meeting.date_time);
    return meetingDate >= now && meetingDate <= inFifteenDays;
  }).length;

  const calendarEvents = meetings.map((meeting) => ({
    title: meeting.meeting_topic,
    start: new Date(meeting.date_time),
    end: new Date(new Date(meeting.date_time).setHours(
      new Date(meeting.date_time).getHours() + 1
    )),
    allDay: false,
    resource: { location: meeting.location, client: meeting.client_name },
  }));

  return (
    <div className="dashboard-container">
      <DashboardNavbar unreadCount={unreadNotifications} />

      <div className="dashboard-header">
        <div className="dashboard-company">
          {company.logo_url && (
            <img
              className="dashboard-company-logo"
              src={company.logo_url}
              alt={`${company.name} logo`}
              referrerPolicy="no-referrer"
              onError={(event) => { event.currentTarget.hidden = true; }}
            />
          )}
          <div>
            <h1 className="dashboard-title">Construction Dashboard</h1>
            <p className="dashboard-company-name">
              {loading.company ? "Loading company..." : company.name}
            </p>
          </div>
        </div>
        <Link to="/meetings" className="meetings-badge">
          <FaBell className="icon" />
          <span>Meetings</span>
          {upcomingMeetingsCount > 0 && (
            <span className="count-bubble">{upcomingMeetingsCount}</span>
          )}
        </Link>
      </div>

      {Object.entries(errors).filter(([, message]) => message).map(([key, message]) => (
        <p className="dashboard-error" role="alert" key={key}>{message}</p>
      ))}

      <div className="quick-stats">
        <div className="stat-card project-stat">
          <FaHardHat className="stat-icon" />
          <h3>Ongoing Projects</h3>
          {loading.projects ? (
            <p className="loading">Loading...</p>
          ) : (
            <p>{ongoingProjectsCount}</p>
          )}
        </div>

        {user.role === "Owner" && (
          <div className="stat-card notification-stat">
            <div className="badge-container">
              <FaHandshake className="stat-icon" />
            </div>
            <h3>Unread Notifications</h3>
            {loading.notifications ? (
              <p className="loading">Loading...</p>
            ) : (
              <p>{unreadNotifications}</p>
            )}
          </div>
        )}
      </div>

      <div className="dashboard-grid">
        <div className="dashboard-left">
          <div className="calendar-section">
            <h2>
              <FaCalendarAlt /> Meeting Calendar
            </h2>
            {loading.meetings ? (
              <p className="loading">Loading meetings...</p>
            ) : meetings.length === 0 ? (
              <p className="dashboard-empty">No meetings scheduled yet.</p>
            ) : (
              <div className="calendar-container">
                <Calendar
                  localizer={localizer}
                  events={calendarEvents}
                  startAccessor="start"
                  endAccessor="end"
                  style={{ height: 500 }}
                  views={["month", "week", "day"]}
                  defaultView="week"
                  eventPropGetter={() => ({
                    style: {
                      backgroundColor: "#FF6B35",
                      borderColor: "#FF6B35",
                      borderRadius: "4px",
                    },
                  })}
                />
              </div>
            )}
          </div>
        </div>

        <div className="dashboard-right">
          <div className="cards-container">
            <Link to="/document" className="card-link">
              <div className="card document-card">
                <FaFileAlt className="card-icon" />
                <h3>Documents</h3>
                <p>Manage project documents</p>
              </div>
            </Link>

            <Link to="/schedule" className="card-link">
              <div className="card schedule-card">
                <FaCalendarAlt className="card-icon" />
                <h3>Project Schedule</h3>
                <p>Track milestones and deadlines</p>
              </div>
            </Link>

            {user.role === "Owner" && (
              <>
                <Link to="/cost" className="card-link">
                  <div className="card cost-card">
                    <FaDollarSign className="card-icon" />
                    <h3>Cost Estimation</h3>
                    <p>Indicative estimates only</p>
                  </div>
                </Link>
                <Link to="/company/settings" className="card-link">
                  <div className="card settings-card-dashboard">
                    <FaSlidersH className="card-icon" />
                    <h3>Company Settings</h3>
                    <p>Profile and task templates</p>
                  </div>
                </Link>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;

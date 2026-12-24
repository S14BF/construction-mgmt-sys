import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext';
import './DashboardNavbar.css'; // External CSS for styling

const DashboardSidebar = () => {
  const [isOpen, setIsOpen] = useState(false); // State to track drawer visibility
  const [logoutError, setLogoutError] = useState('');
  const { user, logout } = useAuth();

  // Function to toggle the drawer visibility
  const toggleDrawer = () => {
    setIsOpen(!isOpen);
  };

  const handleLogout = async () => {
    setLogoutError('');
    try {
      await logout();
    } catch (error) {
      setLogoutError(error.response?.data?.error || 'Could not sign out. Please try again.');
    }
  };

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (isOpen && !event.target.closest('.dashboard-sidebar') && !event.target.closest('.hamburger-icon')) {
        setIsOpen(false);
      }
    };

    document.addEventListener('click', handleClickOutside);
    return () => {
      document.removeEventListener('click', handleClickOutside);
    };
  }, [isOpen]);

  return (
    <div>
      {/* Sidebar Drawer */}
      <div className={`dashboard-sidebar ${isOpen ? 'open' : ''}`}>
      <div className="sidebar-logo-dash" style={{ color: 'white' }}>
  <h2>Ease My Construction</h2>
</div>
        <ul className="sidebar-list">
          <li className="sidebar-item">
            <Link to="/home" className="sidebar-link">
              <i className="fas fa-home"></i> Home
            </Link>
          </li>
          <li className="sidebar-item">
            <span className="sidebar-account">
              {user?.full_name} · {user?.role}
            </span>
          </li>
          {user?.role === 'Owner' && (
            <li className="sidebar-item">
              <Link to="/team" className="sidebar-link">
                <i className="fas fa-users"></i> Team
              </Link>
            </li>
          )}
          {user?.role === 'Owner' && (
            <li className="sidebar-item">
              <Link to="/company/settings" className="sidebar-link">
                <i className="fas fa-sliders-h"></i> Company settings
              </Link>
            </li>
          )}
          <li className="sidebar-item">
            <Link to="/account/password" className="sidebar-link">
              <i className="fas fa-key"></i> Change password
            </Link>
          </li>
          <li className="sidebar-item">
            <button type="button" className="sidebar-link sidebar-button" onClick={handleLogout}>
              <i className="fas fa-sign-out-alt"></i> Sign out
            </button>
          </li>
        </ul>
        {logoutError && <p className="sidebar-error" role="alert">{logoutError}</p>}
      </div>

      {/* Hamburger Icon */}
      <button className="hamburger-icon" onClick={toggleDrawer}>
        ☰
      </button>
    </div>
  );
};

export default DashboardSidebar;
import { Link } from "react-router-dom";

export default function Navbar({ name, role = null, onLogout, navLinks = [] }) {
  const displayName = name || "User";
  const initial = displayName.charAt(0).toUpperCase() || "U";

  return (
    <nav className="topnav">
      <div className="row-actions" style={{ gap: "18px" }}>
        <div className="logo">
          Kode<span>Test</span>
        </div>
        {navLinks.map((item) => (
          <Link key={item.to} to={item.to} className="btn-secondary">
            {item.label}
          </Link>
        ))}
      </div>
      <div className="nav-right">
        <div className="user-profile">
          {role && (
            <span className={`badge ${role === "teacher" ? "badge-teal" : "badge-blue"}`}>
              {role === "teacher" ? "Teacher" : "Student"}
            </span>
          )}
          <div className="user-avatar">{initial}</div>
          <span className="user-name-text">{displayName}</span>
        </div>
        <button type="button" className="btn-logout" onClick={onLogout}>
          Logout
        </button>
      </div>
    </nav>
  );
}

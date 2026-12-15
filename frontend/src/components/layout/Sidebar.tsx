
interface SidebarProps {
  activePage: string;
  onNavigate: (page: string) => void;
}

const menuItems = [
  { id: "dashboard", label: "Dashboard", icon: "▦" },
  { id: "instagram", label: "Instagram", icon: "◎" },
  { id: "leads", label: "Leads", icon: "♙" },
  { id: "properties", label: "Properties", icon: "⌂" },
  { id: "quotations", label: "Quotations", icon: "▤" },
  { id: "followups", label: "Follow-ups", icon: "◷" },
  { id: "site-visits", label: "Site Visits", icon: "⌖" },
  { id: "automation", label: "Automation", icon: "⚙" },
  { id: "reports", label: "Reports", icon: "▥" },
  { id: "settings", label: "Settings", icon: "⚙" },
];

export default function Sidebar({
  activePage,
  onNavigate,
}: SidebarProps) {
  return (
    <aside className="sidebar">
      <style>{`
        .sidebar {
          width: 250px;
          min-width: 250px;
          height: 100vh;
          min-height: 0;
          display: flex;
          flex-direction: column;
          background: linear-gradient(
            180deg,
            #4f5bd5 0%,
            #962fbf 48%,
            #d62976 100%
          );
          color: #fff;
          padding: 20px 14px;
          box-shadow: 5px 0 25px #962fbf20;
          overflow-y: auto;
          flex-shrink: 0;
        }

        .sidebar-brand {
          padding: 8px 12px 22px;
          border-bottom: 1px solid #ffffff35;
          margin-bottom: 18px;
        }

        .sidebar-brand h2 {
          margin: 0;
          font-size: 26px;
          font-weight: 900;
          letter-spacing: -.8px;
          color: #fff;
        }

        .sidebar-brand span {
          display: block;
          margin-top: 7px;
          color: #ffe0f0;
          font-size: 10px;
          font-weight: 800;
          letter-spacing: 2px;
          text-transform: uppercase;
        }

        .sidebar nav {
          display: flex;
          flex-direction: column;
          gap: 6px;
          flex: 1;
        }

        .sidebar-link {
          width: 100%;
          display: flex;
          align-items: center;
          gap: 13px;
          padding: 11px 13px;
          border: 1px solid transparent;
          border-radius: 10px;
          background: transparent;
          color: #fcecff;
          font-size: 13px;
          font-weight: 650;
          text-align: left;
          cursor: pointer;
          transition: all .2s ease;
        }

        .sidebar-link:hover {
          background: #ffffff20;
          color: #fff;
          transform: translateX(2px);
        }

        .sidebar-link.active {
          color: #962fbf;
          background: #fff;
          border-color: #fce7f3;
          box-shadow: 0 5px 16px #4f1b7040;
          font-weight: 800;
        }

        .sidebar-icon {
          width: 27px;
          height: 27px;
          display: grid;
          place-items: center;
          flex-shrink: 0;
          border-radius: 8px;
          background: #ffffff20;
          color: #ffd6eb;
          font-size: 18px;
          font-weight: 800;
        }

        .sidebar-link.active .sidebar-icon {
          background: #fce7f3;
          color: #c13584;
        }

        .sidebar-footer {
          border-top: 1px solid #ffffff35;
          padding: 17px 12px 5px;
          display: flex;
          flex-direction: column;
          gap: 6px;
        }

        .sidebar-footer span {
          color: #fff;
          font-size: 12px;
          font-weight: 800;
        }

        .sidebar-footer small {
          color: #ffe0f0;
          font-size: 10px;
        }

        @media (max-width: 800px) {
          .sidebar {
            width: 100%;
            min-width: 0;
            height: auto;
            min-height: auto;
            padding: 12px;
          }

          .sidebar nav {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
          }

          .sidebar-brand {
            padding-bottom: 13px;
            margin-bottom: 12px;
          }

          .sidebar-footer {
            display: none;
          }
        }
      `}</style>

      <div className="sidebar-brand">
        <h2>SocialFlow</h2>
        <span>Real Estate CRM</span>
      </div>

      <nav aria-label="Main navigation">
        {menuItems.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`sidebar-link ${
              activePage === item.id ? "active" : ""
            }`}
            onClick={() => onNavigate(item.id)}
            aria-current={activePage === item.id ? "page" : undefined}
          >
            <span className="sidebar-icon">{item.icon}</span>
            <span>{item.label}</span>
          </button>
        ))}
      </nav>

      <div className="sidebar-footer">
        <span>SocialFlow CRM</span>
        <small>Management workspace</small>
      </div>
    </aside>
  );
}

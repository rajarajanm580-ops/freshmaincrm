
interface HeaderProps {
  title: string;
  username?: string;
  onLogout: () => void;
}

export default function Header({
  title,
  username = "User",
  onLogout,
}: HeaderProps) {
  return (
    <header className="app-header">
      <style>{`
        .app-header {
          min-height: 68px;
          padding: 12px 24px;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 16px;
          flex-wrap: wrap;
          background: linear-gradient(110deg, #ffffff, #fff5f5, #fff9e9);
          border-bottom: 1px solid #f0d5d9;
          box-shadow: 0 3px 14px #8f1d2c0d;
          flex-shrink: 0;
        }

        .app-header h1 {
          margin: 0;
          font-size: 22px;
          font-weight: 850;
          letter-spacing: -.5px;
          color: #8f1d2c;
        }

        .app-header p {
          margin: 5px 0 0;
          color: #8b7379;
          font-size: 12px;
        }

        .header-user {
          display: flex;
          align-items: center;
          gap: 12px;
        }

        .header-user span {
          background: #fff1f3;
          border: 1px solid #f0cbd2;
          color: #9f263b;
          padding: 9px 14px;
          border-radius: 30px;
          font-size: 12px;
          font-weight: 800;
        }

        .header-user button {
          border: 0;
          border-radius: 9px;
          padding: 10px 16px;
          background: linear-gradient(135deg, #c62828, #8f1d2c);
          color: white;
          font-weight: 750;
          font-size: 12px;
          cursor: pointer;
          transition: .2s;
        }

        .header-user button:hover {
          transform: translateY(-1px);
          box-shadow: 0 5px 13px #c6282840;
        }

        @media (max-width: 600px) {
          .app-header {
            padding: 12px 14px;
          }

          .app-header h1 {
            font-size: 19px;
          }
        }
      `}</style>

      <div>
        <h1>{title}</h1>
        <p>SocialFlow CRM Management Workspace</p>
      </div>

      <div className="header-user">
        <span>👤 {username}</span>
        <button type="button" onClick={onLogout}>
          Logout ↗
        </button>
      </div>
    </header>
  );
}

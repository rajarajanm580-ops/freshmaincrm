
import type { ReactNode } from "react";
import Sidebar from "../components/layout/Sidebar";
import Header from "../components/layout/Header";

interface AppLayoutProps {
  activePage: string;
  title: string;
  username?: string;
  onNavigate: (page: string) => void;
  onLogout: () => void;
  children: ReactNode;
}

export default function AppLayout({
  activePage,
  title,
  username,
  onNavigate,
  onLogout,
  children,
}: AppLayoutProps) {
  return (
    <div className="app-layout">
      <Sidebar activePage={activePage} onNavigate={onNavigate} />

      <div className="app-main">
        <Header title={title} username={username} onLogout={onLogout} />
        <main className="app-content">{children}</main>
      </div>

      <style>{`
        .app-layout {
          display: flex;
          width: 100%;
          height: 100vh;
          min-height: 0;
          overflow: hidden;
          background: #fff9f7;
        }

        .app-layout .sidebar {
          flex: 0 0 250px;
          width: 250px;
          min-width: 250px;
          height: 100vh;
          overflow-y: auto;
          z-index: 20;
        }

        .app-main {
          display: flex;
          flex: 1;
          flex-direction: column;
          width: calc(100% - 250px);
          min-width: 0;
          min-height: 0;
          height: 100vh;
          overflow: hidden;
        }

        .app-content {
          flex: 1;
          width: 100%;
          min-width: 0;
          min-height: 0;
          padding: 20px 24px;
          overflow-x: hidden;
          overflow-y: auto;
          background: #fff9f7;
        }

        .app-content:has(.instagram-page) {
          display: flex;
          flex-direction: column;
          padding: 0;
          overflow: hidden;
        }

        @media (max-width: 800px) {
          .app-layout {
            height: auto;
            min-height: 100vh;
            flex-direction: column;
            overflow: visible;
          }

          .app-layout .sidebar {
            flex: 0 0 auto;
            width: 100%;
            min-width: 0;
            height: auto;
            overflow: visible;
          }

          .app-main {
            width: 100%;
            height: auto;
            min-height: calc(100vh - 70px);
            overflow: visible;
          }

          .app-content {
            padding: 15px;
            overflow: visible;
          }

          .app-content:has(.instagram-page) {
            padding: 0;
            overflow: visible;
          }
        }
      `}</style>
    </div>
  );
}

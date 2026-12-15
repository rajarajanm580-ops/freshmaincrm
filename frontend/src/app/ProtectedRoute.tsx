
import type { ReactNode } from "react";
import { getAccessToken } from "../services/api";

interface ProtectedRouteProps {
  children: ReactNode;
}

export default function ProtectedRoute({
  children,
}: ProtectedRouteProps) {
  const token = getAccessToken();

  if (!token) {
    return null;
  }

  return <>{children}</>;
}

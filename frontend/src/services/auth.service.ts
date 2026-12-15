import { authApi } from "./api";
import type {
  LoginRequest,
  LoginResponse,
} from "../types/auth";

export const authService = {
  async login(credentials: LoginRequest): Promise<LoginResponse> {
    return authApi.login(
      credentials.username,
      credentials.password
    );
  },

  logout(): void {
    authApi.logout();
  },
};
import { AuthTokenResponse, MessageResponse, UserCategory, UserPublic } from "../types/api";
import { apiClient, setAccessToken } from "./client";

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
  user_category: UserCategory;
  organization?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface UpdateProfilePayload {
  name?: string;
  user_category?: UserCategory;
  organization?: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export interface ForgotPasswordPayload {
  email: string;
}

export interface ResetPasswordPayload {
  token: string;
  new_password: string;
}

export async function registerUser(payload: RegisterPayload): Promise<AuthTokenResponse> {
  const { data } = await apiClient.post<AuthTokenResponse>("/auth/register", payload);
  setAccessToken(data.access_token);
  return data;
}

export async function loginUser(payload: LoginPayload): Promise<AuthTokenResponse> {
  const { data } = await apiClient.post<AuthTokenResponse>("/auth/login", payload);
  setAccessToken(data.access_token);
  return data;
}

export async function refreshSession(): Promise<AuthTokenResponse> {
  const { data } = await apiClient.post<AuthTokenResponse>("/auth/refresh");
  setAccessToken(data.access_token);
  return data;
}

export async function fetchCurrentUser(): Promise<UserPublic> {
  const { data } = await apiClient.get<UserPublic>("/auth/me");
  return data;
}

export async function logoutUser(): Promise<void> {
  try {
    await apiClient.post("/auth/logout");
  } finally {
    setAccessToken(null);
  }
}

export async function getMyProfile(): Promise<UserPublic> {
  const { data } = await apiClient.get<UserPublic>("/users/me");
  return data;
}

export async function updateMyProfile(payload: UpdateProfilePayload): Promise<UserPublic> {
  const { data } = await apiClient.patch<UserPublic>("/users/me", payload);
  return data;
}

export async function changePassword(
  payload: ChangePasswordPayload
): Promise<MessageResponse> {
  const { data } = await apiClient.post<MessageResponse>("/users/me/change-password", payload);
  return data;
}

export async function forgotPassword(
  payload: ForgotPasswordPayload
): Promise<MessageResponse> {
  const { data } = await apiClient.post<MessageResponse>("/auth/forgot-password", payload);
  return data;
}

export async function resetPassword(
  payload: ResetPasswordPayload
): Promise<MessageResponse> {
  const { data } = await apiClient.post<MessageResponse>("/auth/reset-password", payload);
  return data;
}

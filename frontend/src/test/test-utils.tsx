import { ReactElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, RenderOptions } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import * as authApi from "../api/authApi";
import { setAccessToken } from "../api/client";
import { AuthProvider } from "../context/AuthContext";
import { UserPublic } from "../types/api";
import { makeAuthTokenResponse, makeAxiosError, mockRegularUser } from "./mocks/fixtures";

export function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
      },
      mutations: {
        retry: false,
      },
    },
  });
}

export interface RenderWithProvidersOptions extends Omit<RenderOptions, "wrapper"> {
  route?: string;
  initialUser?: UserPublic | null;
  withAuth?: boolean;
  mockInitialSession?: boolean;
  queryClient?: QueryClient;
}

export function renderWithProviders(
  ui: ReactElement,
  {
    route = "/",
    initialUser = mockRegularUser,
    withAuth = true,
    mockInitialSession = true,
    queryClient = createTestQueryClient(),
    ...renderOptions
  }: RenderWithProvidersOptions = {}
) {
  if (withAuth && mockInitialSession) {
    if (initialUser) {
      setAccessToken("mock-jwt-access-token");
      vi.spyOn(authApi, "refreshSession").mockResolvedValue(makeAuthTokenResponse(initialUser));
    } else {
      setAccessToken(null);
      vi.spyOn(authApi, "refreshSession").mockRejectedValue(
        makeAxiosError(401, "AUTH_INVALID_TOKEN", "No active session.")
      );
    }
  }

  function Wrapper({ children }: { children: React.ReactNode }) {
    const inner = (
      <MemoryRouter initialEntries={[route]}>
        <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
      </MemoryRouter>
    );

    if (withAuth) {
      return (
        <MemoryRouter initialEntries={[route]}>
          <QueryClientProvider client={queryClient}>
            <AuthProvider>{children}</AuthProvider>
          </QueryClientProvider>
        </MemoryRouter>
      );
    }
    return inner;
  }

  return {
    user: userEvent.setup(),
    queryClient,
    ...render(ui, { wrapper: Wrapper, ...renderOptions }),
  };
}

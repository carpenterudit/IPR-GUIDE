import { Route, Routes } from "react-router-dom";
import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as authApi from "../api/authApi";
import { getAccessToken, setAccessToken } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AuthPage } from "../pages/AuthPage";
import { ForgotPasswordPage } from "../pages/ForgotPasswordPage";
import { ResetPasswordPage } from "../pages/ResetPasswordPage";
import {
  makeAuthTokenResponse,
  makeAxiosError,
  mockRegularUser,
} from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

function AuthStateProbe() {
  const { user, isLoading, logout, clearLocalSession } = useAuth();
  if (isLoading) return <div>Loading session...</div>;
  return (
    <div>
      <span data-testid="auth-user">{user ? user.email : "Guest"}</span>
      <button type="button" onClick={() => void logout()}>
        Logout Now
      </button>
      <button type="button" onClick={() => clearLocalSession()}>
        Clear Local Session
      </button>
    </div>
  );
}

describe("Authentication Context & Auth Flows (M2 & M9.3)", () => {
  it("restores authenticated session via refreshSession, logs out, and clears expired session", async () => {
    const logoutSpy = vi.spyOn(authApi, "logoutUser").mockResolvedValue();
    const { user } = renderWithProviders(<AuthStateProbe />, {
      initialUser: mockRegularUser,
    });

    await waitFor(() => {
      expect(screen.getByTestId("auth-user")).toHaveTextContent(mockRegularUser.email);
    });

    await user.click(screen.getByRole("button", { name: "Logout Now" }));
    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId("auth-user")).toHaveTextContent("Guest");
    });

    // Simulate local session expiration / clearing
    setAccessToken("stale-token");
    await user.click(screen.getByRole("button", { name: "Clear Local Session" }));
    expect(getAccessToken()).toBeNull();
  });

  it("handles unauthenticated startup when refreshSession rejects", async () => {
    setAccessToken("expired-token");
    renderWithProviders(<AuthStateProbe />, {
      initialUser: null,
    });

    await waitFor(() => {
      expect(screen.getByTestId("auth-user")).toHaveTextContent("Guest");
    });
    expect(getAccessToken()).toBeNull();
  });

  it("validates login credentials error, loading state, and navigates cleanly on success", async () => {
    let resolveLogin!: (val: ReturnType<typeof makeAuthTokenResponse>) => void;
    const loginSpy = vi
      .spyOn(authApi, "loginUser")
      .mockRejectedValueOnce(
        makeAxiosError(401, "AUTH_INVALID_CREDENTIALS", "Invalid email or password.")
      )
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveLogin = resolve;
          })
      );

    const { user } = renderWithProviders(
      <Routes>
        <Route path="/login" element={<AuthPage initialMode="login" />} />
        <Route path="/inventions" element={<div>Inventions Workspace</div>} />
      </Routes>,
      { route: "/login", initialUser: null }
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Welcome back\./i })).toBeInTheDocument();
    });

    const emailInput = screen.getByLabelText(/Email address/i);
    const passwordInput = screen.getByLabelText("Password");
    expect(emailInput).toBeRequired();
    expect(passwordInput).toBeRequired();

    const getSignInSubmitButton = () =>
      screen
        .getAllByRole("button", { name: /^Sign in$/i })
        .find((el) => (el as HTMLButtonElement).type === "submit")!;

    await user.type(emailInput, "alice@example.edu");
    await user.type(passwordInput, "WrongPass1");
    await user.click(getSignInSubmitButton());

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");

    // Second attempt tests loading button + navigation
    await user.clear(passwordInput);
    await user.type(passwordInput, "CorrectPass1");
    await user.click(getSignInSubmitButton());

    await waitFor(() => expect(loginSpy).toHaveBeenCalledTimes(2));
    expect(getSignInSubmitButton()).toBeDisabled();

    resolveLogin(makeAuthTokenResponse(mockRegularUser));
    expect(await screen.findByText("Inventions Workspace")).toBeInTheDocument();
  });

  it("shows live Retry-After cooldown banner on HTTP 429 login and counts down to 0", async () => {
    vi.spyOn(authApi, "refreshSession").mockRejectedValue(
      makeAxiosError(401, "AUTH_REQUIRED", "No session")
    );
    vi.spyOn(authApi, "loginUser").mockRejectedValue(
      makeAxiosError(429, "RATE_LIMIT_EXCEEDED", "Too many login attempts.", {
        retryAfterHeader: "3",
        details: { retry_after_seconds: 3 },
      })
    );

    vi.useFakeTimers({ shouldAdvanceTime: true });
    renderWithProviders(<AuthPage initialMode="login" />, {
      route: "/login",
      initialUser: null,
      mockInitialSession: false,
    });

    await waitFor(() => {
      expect(screen.getByLabelText(/Email address/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Email address/i), {
      target: { value: "alice@example.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "Secret123" },
    });
    const signInSubmit = screen
      .getAllByRole("button", { name: /^Sign in$/i })
      .find((el) => (el as HTMLButtonElement).type === "submit")!;
    fireEvent.click(signInSubmit);

    expect(await screen.findByRole("alert")).toHaveTextContent("Too many login attempts.");
    expect(screen.getByText(/Please wait 3s before trying again/i)).toBeInTheDocument();
    const submitBtn = screen.getByRole("button", { name: /Try again in 3s/i });
    expect(submitBtn).toBeDisabled();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(screen.getByText(/Please wait 2s before trying again/i)).toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    await waitFor(() => {
      const enabledBtn = screen
        .getAllByRole("button", { name: /^Sign in$/i })
        .find((el) => (el as HTMLButtonElement).type === "submit")!;
      expect(enabledBtn).toBeEnabled();
    });
  });

  it("supports registration mode with organization, handles validation error, and succeeds", async () => {
    const regSpy = vi
      .spyOn(authApi, "registerUser")
      .mockRejectedValueOnce(
        makeAxiosError(422, "VALIDATION_ERROR", "Password must include at least one number.")
      )
      .mockResolvedValueOnce(makeAuthTokenResponse(mockRegularUser));

    const { user } = renderWithProviders(
      <Routes>
        <Route path="/register" element={<AuthPage initialMode="register" />} />
        <Route path="/inventions" element={<div>Registered Home</div>} />
      </Routes>,
      { route: "/register", initialUser: null }
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Create account/i })).toBeInTheDocument();
    });

    await user.type(screen.getByLabelText("Full Name"), "Alice Inventor");
    await user.selectOptions(screen.getByLabelText("Role / Category"), "inventor");
    await user.type(screen.getByLabelText("Organization"), "Tech University");
    await user.type(screen.getByLabelText(/Email address/i), "alice@example.edu");
    await user.type(screen.getByLabelText("Password"), "LettersOnly!");
    await user.click(screen.getByRole("button", { name: "Create Account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Password must include at least one number."
    );

    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "ValidPass123");
    await user.click(screen.getByRole("button", { name: "Create Account" }));

    await waitFor(() => expect(regSpy).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Registered Home")).toBeInTheDocument();
  });

  it("validates Forgot Password email, renders non-enumerating success, and respects 429 cooldown", async () => {
    const forgotSpy = vi
      .spyOn(authApi, "forgotPassword")
      .mockResolvedValueOnce({
        message: "If an account exists for that email, reset instructions have been processed.",
      })
      .mockRejectedValueOnce(
        makeAxiosError(429, "RATE_LIMIT_EXCEEDED", "Reset requests temporarily limited.", {
          retryAfterHeader: "30",
        })
      );

    const { user } = renderWithProviders(<ForgotPasswordPage />, {
      route: "/forgot-password",
      initialUser: null,
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Forgot Password" })).toBeInTheDocument();
    });

    // Submit with invalid email (bypassing native HTML email check via fireEvent.submit)
    await user.type(screen.getByLabelText(/Email address/i), "not-an-email");
    fireEvent.submit(screen.getByRole("button", { name: "Send Reset Request" }).closest("form")!);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Please enter a valid email address."
    );

    await user.clear(screen.getByLabelText(/Email address/i));
    await user.type(screen.getByLabelText(/Email address/i), "alice@example.edu");
    await user.click(screen.getByRole("button", { name: "Send Reset Request" }));

    expect(
      await screen.findByText(/If an account exists for that email, reset instructions/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/When SMTP email delivery is configured/i)).toBeInTheDocument();

    // Second submit triggers 429 cooldown
    await user.click(screen.getByRole("button", { name: "Send Reset Request" }));
    await waitFor(() => expect(forgotSpy).toHaveBeenCalledTimes(2));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Reset requests temporarily limited."
    );
    expect(screen.getByRole("button", { name: /Try again in 30s/i })).toBeDisabled();
  });

  it("extracts URL reset token, validates mismatch/policy, handles invalid tokens, and resets password", async () => {
    const resetSpy = vi
      .spyOn(authApi, "resetPassword")
      .mockRejectedValueOnce(makeAxiosError(400, "INVALID_RESET_TOKEN", "Reset token has expired."))
      .mockResolvedValueOnce({ message: "Password has been reset successfully." });

    // Case 1: Token supplied via ?token=...
    const { user, unmount } = renderWithProviders(<ResetPasswordPage />, {
      route: "/reset-password?token=valid_query_token_1234567890",
      initialUser: null,
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Reset Password" })).toBeInTheDocument();
    });
    // Manual token input is hidden when URL token exists
    expect(screen.queryByLabelText("Reset Token")).not.toBeInTheDocument();

    // Mismatched confirmation
    await user.type(screen.getByLabelText("New Password"), "ValidNewPass1");
    await user.type(screen.getByLabelText("Confirm New Password"), "Mismatch999");
    await user.click(screen.getByRole("button", { name: "Reset Password" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "New password and confirmation do not match."
    );

    // Expired token backend rejection
    await user.clear(screen.getByLabelText("Confirm New Password"));
    await user.type(screen.getByLabelText("Confirm New Password"), "ValidNewPass1");
    await user.click(screen.getByRole("button", { name: "Reset Password" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Reset token has expired.");
    unmount();

    // Case 2: Manual token paste without ?token=...
    const manualRender = renderWithProviders(<ResetPasswordPage />, {
      route: "/reset-password",
      initialUser: null,
    });
    await waitFor(() => {
      expect(screen.getByLabelText("Reset Token")).toBeInTheDocument();
    });

    await manualRender.user.type(
      screen.getByLabelText("Reset Token"),
      "manual_reset_token_abcdef123456"
    );
    await manualRender.user.type(screen.getByLabelText("New Password"), "StrongPass2026");
    await manualRender.user.type(
      screen.getByLabelText("Confirm New Password"),
      "StrongPass2026"
    );
    await manualRender.user.click(screen.getByRole("button", { name: "Reset Password" }));

    await waitFor(() => expect(resetSpy).toHaveBeenCalledTimes(2));
    expect(await screen.findByText(/Password has been reset successfully/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign In with New Password" })).toHaveAttribute(
      "href",
      "/login"
    );
  });

  it("renders studio hero, toggles password visibility, toggles Ambient studio motion, and switches auth modes", async () => {
    const { user } = renderWithProviders(<AuthPage initialMode="login" />, {
      route: "/login",
      initialUser: null,
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Welcome back\./i })).toBeInTheDocument();
    });

    expect(screen.getByText(/Great ideas/i)).toBeInTheDocument();
    expect(screen.getByText(/a closer look\./i)).toBeInTheDocument();
    expect(
      screen.getByText(/Preliminary IP research only — not legal advice or a patentability determination\./i)
    ).toBeInTheDocument();

    const pwField = screen.getByLabelText("Password") as HTMLInputElement;
    expect(pwField.type).toBe("password");
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(pwField.type).toBe("text");
    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(pwField.type).toBe("password");

    const ambientBtn = screen.getByRole("button", { name: /Ambient studio/i });
    expect(ambientBtn).toHaveAttribute("aria-pressed", "true");
    await user.click(ambientBtn);
    expect(screen.getByRole("button", { name: /Ambient paused/i })).toHaveAttribute(
      "aria-pressed",
      "false"
    );
    expect(screen.getByTestId("workspace-background")).toHaveAttribute("data-paused", "true");

    await user.click(screen.getByRole("button", { name: "Create an account" }));
    expect(screen.getByRole("heading", { name: /Create account/i })).toBeInTheDocument();
    expect(screen.getByLabelText("Full Name")).toBeInTheDocument();
  });
});

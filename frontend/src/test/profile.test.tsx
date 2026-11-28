import { Route, Routes } from "react-router-dom";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as authApi from "../api/authApi";
import { ProfilePage } from "../pages/ProfilePage";
import { makeAxiosError, mockRegularUser } from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

describe("User Profile & Security Settings (M9.3)", () => {
  it("loads profile details with read-only email & role and allows editing preferences", async () => {
    vi.spyOn(authApi, "getMyProfile").mockResolvedValue(mockRegularUser);
    const updateSpy = vi
      .spyOn(authApi, "updateMyProfile")
      .mockRejectedValueOnce(makeAxiosError(422, "VALIDATION_ERROR", "Organization too long."))
      .mockResolvedValueOnce({
        ...mockRegularUser,
        name: "Alice Innovator",
        user_category: "startup",
        organization: "SolarForge Labs",
      });

    const { user } = renderWithProviders(<ProfilePage />, {
      route: "/profile",
      initialUser: mockRegularUser,
    });

    expect(screen.getByText(/Loading your account profile/i)).toBeInTheDocument();

    expect(
      await screen.findByRole("heading", { name: /Account Profile & Security/i })
    ).toBeInTheDocument();
    expect(screen.getByText(mockRegularUser.email)).toBeInTheDocument();
    expect(screen.getByText("user")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Edit Profile" }));

    const emailField = screen.getByLabelText("Email Address (Read-Only)");
    expect(emailField).toBeDisabled();

    const nameField = screen.getByLabelText("Full Name");
    await user.clear(nameField);
    await user.type(nameField, "A");
    fireEvent.submit(screen.getByRole("button", { name: "Save Changes" }).closest("form")!);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Name must be at least 2 characters."
    );

    await user.clear(nameField);
    await user.type(nameField, "Alice Innovator");
    await user.selectOptions(screen.getByLabelText("User Category"), "startup");
    await user.clear(screen.getByLabelText("Organization / University"));
    await user.type(screen.getByLabelText("Organization / University"), "SolarForge Labs");
    await user.click(screen.getByRole("button", { name: "Save Changes" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Organization too long.");

    await user.click(screen.getByRole("button", { name: "Save Changes" }));
    await waitFor(() => expect(updateSpy).toHaveBeenCalledTimes(2));

    expect(await screen.findByRole("status")).toHaveTextContent("Profile updated successfully.");
    expect(screen.getByText("Alice Innovator")).toBeInTheDocument();
    expect(screen.getByText("SolarForge Labs")).toBeInTheDocument();
  });

  it("displays an error alert when profile fails to load", async () => {
    vi.spyOn(authApi, "getMyProfile").mockRejectedValue(
      makeAxiosError(500, "SERVER_ERROR", "Database unavailable.")
    );

    renderWithProviders(<ProfilePage />, {
      route: "/profile",
      initialUser: mockRegularUser,
    });

    expect(await screen.findByRole("alert")).toHaveTextContent("Database unavailable.");
  });

  it("validates change password, handles wrong current password, revokes sessions and redirects to /login", async () => {
    vi.spyOn(authApi, "getMyProfile").mockResolvedValue(mockRegularUser);
    const changePwSpy = vi
      .spyOn(authApi, "changePassword")
      .mockRejectedValueOnce(
        makeAxiosError(401, "AUTH_INVALID_CREDENTIALS", "Current password is incorrect.")
      )
      .mockResolvedValueOnce({ message: "Password updated successfully." });

    const { user } = renderWithProviders(
      <Routes>
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/login" element={<div>Login Redirect Screen</div>} />
      </Routes>,
      { route: "/profile", initialUser: mockRegularUser }
    );

    await screen.findByRole("heading", { name: "Change Password" });

    // Policy check without number
    await user.type(screen.getByLabelText("Current Password"), "OldPass123");
    await user.type(screen.getByLabelText("New Password"), "OnlyLettersHere");
    await user.type(screen.getByLabelText("Confirm New Password"), "OnlyLettersHere");
    fireEvent.submit(screen.getByRole("button", { name: "Update Password" }).closest("form")!);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Password must include at least one letter and one number."
    );

    // Wrong current password backend error
    await user.clear(screen.getByLabelText("New Password"));
    await user.clear(screen.getByLabelText("Confirm New Password"));
    await user.type(screen.getByLabelText("New Password"), "NewStrongPass2");
    await user.type(screen.getByLabelText("Confirm New Password"), "NewStrongPass2");
    await user.click(screen.getByRole("button", { name: "Update Password" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Current password is incorrect.");

    // Valid password update -> clears local session & navigates to /login
    await user.clear(screen.getByLabelText("Current Password"));
    await user.type(screen.getByLabelText("Current Password"), "ActualOldPass1");
    await user.click(screen.getByRole("button", { name: "Update Password" }));

    await waitFor(() => expect(changePwSpy).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Login Redirect Screen")).toBeInTheDocument();
  });
});

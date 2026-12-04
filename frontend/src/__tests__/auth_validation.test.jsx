import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import { LoginPage } from "../pages/LoginPage";
import { RegisterPage } from "../pages/RegisterPage";
import { AuthProvider } from "../context/AuthContext";
import { ToastProvider } from "../context/ToastContext";
import * as apiModule from "../services/api";

const renderWithProviders = (ui) => {
  return render(
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>{ui}</ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
};

describe("Frontend Authentication & Form Validation Tests", () => {
  beforeEach(() => {
    vi.spyOn(apiModule.api, "post").mockImplementation((endpoint) => {
      if (endpoint === "/auth/refresh") {
        return Promise.reject(new Error("No active session"));
      }
      return Promise.resolve({});
    });
  });

  it("renders login form with all essential controls", async () => {
    renderWithProviders(<LoginPage />);
    expect(screen.getByText(/sign in to codementor ai/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("displays client validation error when submitting empty login form", async () => {
    renderWithProviders(<LoginPage />);
    const submitBtn = screen.getByRole("button", { name: /sign in/i });

    fireEvent.click(submitBtn);

    expect(
      await screen.findByText(/please enter both email and password/i)
    ).toBeInTheDocument();
  });

  it("renders register form with dynamic password requirements checklist", async () => {
    renderWithProviders(<RegisterPage />);
    expect(screen.getByText(/create developer account/i)).toBeInTheDocument();
    expect(screen.getByText(/8\+ characters/i)).toBeInTheDocument();
    expect(screen.getByText(/1 uppercase letter/i)).toBeInTheDocument();
    expect(screen.getByText(/1 lowercase letter/i)).toBeInTheDocument();
    expect(screen.getByText(/1 number or symbol/i)).toBeInTheDocument();
  });

  it("validates password matching on registration form", async () => {
    renderWithProviders(<RegisterPage />);
    const emailInput = screen.getByLabelText(/email address/i);
    const passwordInput = screen.getByLabelText(/^password/i);
    const confirmInput = screen.getByLabelText(/confirm password/i);
    const submitBtn = screen.getByRole("button", { name: /create account/i });

    fireEvent.change(emailInput, { target: { value: "test@example.com" } });
    fireEvent.change(passwordInput, { target: { value: "StrongPass123!" } });
    fireEvent.change(confirmInput, { target: { value: "DifferentPass123!" } });

    fireEvent.click(submitBtn);

    expect(await screen.findByText(/passwords do not match/i)).toBeInTheDocument();
  });
});

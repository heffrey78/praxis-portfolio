import { describe, it, expect } from 'vitest';
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { ApolloClient, InMemoryCache, ApolloProvider } from "@apollo/client";
import { router } from "./routes";
import { Suspense } from "react";

// Create a mock Apollo Client instance for testing
const mockApolloClient = new ApolloClient({
  cache: new InMemoryCache(),
  // You might need defaultOptions or link depending on test needs,
  // but for provider context, cache is often enough initially.
});

describe('Application Routes', () => {
  const renderWithRouter = (initialEntry = "/") => {
    const testRouter = createMemoryRouter(router.routes, {
      initialEntries: [initialEntry],
    });

    const utils = render(
      <ApolloProvider client={mockApolloClient}>
        <Suspense fallback={<div>Loading...</div>}>
          <RouterProvider router={testRouter} />
        </Suspense>
      </ApolloProvider>
    );

    return {
      ...utils,
      user: userEvent.setup(),
      router: testRouter,
    };
  };

  describe("Navigation", () => {
    it("allows users to navigate between pages", async () => {
      // Given: A user starts on the home page
      const { user, router } = renderWithRouter("/");

      // When: They click the history link in the navigation
      const historyLink = screen.getByRole("link", {
        name: /go to history page/i,
      });
      await user.click(historyLink);

      // Then: The router state should reflect the new path
      await waitFor(() => {
        expect(router.state.location.pathname).toBe("/history");
      });

      // When: They click to go back home
      const homeLink = screen.getByRole("link", { name: /go to home page/i });
      await user.click(homeLink);

      // Then: The router state should change back to home
      await waitFor(() => {
        expect(router.state.location.pathname).toBe("/");
      });
    });

    it("supports keyboard navigation", async () => {
      // Given: A user starts on the home page
      const { user } = renderWithRouter("/");

      // When: They use the tab key to navigate
      await user.tab();

      // Then: They should be able to focus navigation elements
      const firstLink = screen.getByRole("link", { name: /go to home page/i });
      expect(document.activeElement).toBe(firstLink);

      await user.tab();
      const secondLink = screen.getByRole("link", {
        name: /go to history page/i,
      });
      expect(document.activeElement).toBe(secondLink);
    });
  });

  describe("Error Handling", () => {
    it("shows error page for invalid routes", async () => {
      // Given: A user visits an invalid URL
      renderWithRouter("/invalid-path");

      // Then: They should see an error message
      await waitFor(() => {
        expect(
          screen.getByRole("heading", { name: /not found/i })
        ).toBeInTheDocument();
      });

      // And: They should have a way to return to the home page
      expect(
        screen.getByRole("link", { name: /back to home/i })
      ).toBeInTheDocument();
    });

    it("allows returning to home from error page", async () => {
      // Given: A user is on an error page
      const { user } = renderWithRouter("/invalid-path");

      // When: They click to return home
      const homeLink = screen.getByRole("link", { name: /back to home/i });
      await user.click(homeLink);

      // Then: They should be taken back to the home page
      await waitFor(() => {
        expect(router.state.location.pathname).toBe("/");
      });
    });
  });
}); 
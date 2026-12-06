import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderOptions } from "@testing-library/react";
import { type ReactElement } from "react";
import { MemoryRouter, type MemoryRouterProps } from "react-router-dom";
import { AuthContext, type AuthState } from "./auth/AuthContext";
import type { UserPublic } from "./api/client";
import { ToastProvider } from "./components/ui/Toast";

const DEFAULT_TEST_USER: UserPublic = {
  id: 1,
  full_name: "Test Admin",
  email: "admin@example.com",
  role: "super_admin",
  team: null,
  is_active: true,
};

export interface RenderWithQueryOptions extends Omit<RenderOptions, "wrapper"> {
  user?: UserPublic | null;
}

/** Harness: fresh QueryClient per render; API module should be vi.mock'd. */
export function renderWithQuery(
  ui: ReactElement,
  options?: RenderWithQueryOptions,
) {
  const { user = DEFAULT_TEST_USER, ...renderOptions } = options || {};
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const authValue: AuthState = {
    user,
    loading: false,
    login: async () => null,
    logout: async () => {},
    refresh: async () => {},
  };
  return render(ui, {
    wrapper: ({ children }) => (
      <QueryClientProvider client={client}>
        <AuthContext.Provider value={authValue}>
          <ToastProvider>
            <MemoryRouter>{children}</MemoryRouter>
          </ToastProvider>
        </AuthContext.Provider>
      </QueryClientProvider>
    ),
    ...renderOptions,
  });
}

export interface RenderWithRouterOptions extends Omit<RenderOptions, "wrapper"> {
  route?: string;
  routerOptions?: MemoryRouterProps;
  queryClient?: QueryClient;
  user?: UserPublic | null;
}

export function renderWithRouter(
  ui: ReactElement,
  options?: RenderWithRouterOptions,
) {
  const {
    route = "/",
    routerOptions,
    queryClient,
    user = DEFAULT_TEST_USER,
    ...renderOptions
  } = options || {};
  const client =
    queryClient ??
    new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
  const authValue: AuthState = {
    user,
    loading: false,
    login: async () => null,
    logout: async () => {},
    refresh: async () => {},
  };

  return {
    ...render(ui, {
      wrapper: ({ children }) => (
        <QueryClientProvider client={client}>
          <AuthContext.Provider value={authValue}>
            <ToastProvider>
              <MemoryRouter initialEntries={[route]} {...routerOptions}>
                {children}
              </MemoryRouter>
            </ToastProvider>
          </AuthContext.Provider>
        </QueryClientProvider>
      ),
      ...renderOptions,
    }),
    queryClient: client,
  };
}

export const noErr = (m: {
  GET?: unknown;
  POST?: unknown;
  PATCH?: unknown;
  PUT?: unknown;
  DELETE?: unknown;
}) => m;

/**
 * Placeholder handler definitions untuk MSW (Mock Service Worker).
 * Tambahkan handler HTTP di sini saat menguji integrasi API backend.
 */
export interface MockHandler {
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  path: string;
  response: unknown;
  status?: number;
}

export const handlers: MockHandler[] = [
  {
    method: "GET",
    path: "/health",
    response: { status: "ok" },
    status: 200,
  },
];

/**
 * DIHASILKAN dari openapi.yaml (placeholder kontrak API backend).
 * Jalankan generator OpenAPI (mis. `openapi-typescript`) saat openapi.yaml tersedia.
 */

export interface paths {
  "/health": {
    get: {
      responses: {
        200: {
          content: {
            "application/json": { status: string };
          };
        };
      };
    };
  };
}

export interface components {
  schemas: Record<string, unknown>;
}

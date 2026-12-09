import { createServer } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { getAbsoluteFSPath } from "swagger-ui-dist";

const __dirname = fileURLToPath(new URL(".", import.meta.url));
const ROOT_DIR = resolve(__dirname, "..");
const BUNDLED_SPEC_PATH = join(ROOT_DIR, "dist", "openapi.yaml");
const SWAGGER_UI_DIR = getAbsoluteFSPath();
const EXPLICIT_PORT = Boolean(process.env.PORT);
const INITIAL_PORT = Number(process.env.PORT || 8080);
const HOST = process.env.HOST || "127.0.0.1";

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".yaml": "application/yaml; charset=utf-8",
  ".yml": "application/yaml; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".svg": "image/svg+xml",
};

const SWAGGER_HTML = `<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>ngkos API — Swagger UI</title>
    <link rel="stylesheet" href="/swagger-ui.css" />
    <style>
      html { box-sizing: border-box; overflow-y: scroll; }
      *, *::before, *::after { box-sizing: inherit; }
      body { margin: 0; background: #fafafa; }
    </style>
  </head>
  <body>
    <div id="swagger-ui"></div>
    <script src="/swagger-ui-bundle.js"></script>
    <script src="/swagger-ui-standalone-preset.js"></script>
    <script>
      window.onload = function () {
        window.ui = SwaggerUIBundle({
          url: "/openapi.yaml",
          dom_id: "#swagger-ui",
          deepLinking: true,
          persistAuthorization: true,
          displayRequestDuration: true,
          filter: true,
          presets: [
            SwaggerUIBundle.presets.apis,
            SwaggerUIStandalonePreset,
          ],
          layout: "StandaloneLayout",
        });
      };
    </script>
  </body>
</html>
`;

if (!existsSync(BUNDLED_SPEC_PATH)) {
  console.error(
    `Bundled spec not found at ${BUNDLED_SPEC_PATH}. Run "npm run bundle" first.`
  );
  process.exit(1);
}

const server = createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];

  if (urlPath === "/" || urlPath === "/index.html") {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(SWAGGER_HTML);
    return;
  }

  if (urlPath === "/openapi.yaml") {
    res.writeHead(200, {
      "Content-Type": "application/yaml; charset=utf-8",
      "Cache-Control": "no-store",
    });
    res.end(readFileSync(BUNDLED_SPEC_PATH, "utf-8"));
    return;
  }

  const cleanRel = urlPath.replace(/^\/+/, "");
  const assetPath = resolve(SWAGGER_UI_DIR, cleanRel);
  if (!assetPath.startsWith(SWAGGER_UI_DIR) || !existsSync(assetPath)) {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Not Found");
    return;
  }

  const ext = extname(assetPath).toLowerCase();
  res.writeHead(200, {
    "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
  });
  res.end(readFileSync(assetPath));
});

function startListening(port) {
  server.once("error", (err) => {
    if (err.code === "EADDRINUSE" && !EXPLICIT_PORT && port < INITIAL_PORT + 20) {
      console.warn(`Port ${port} is already in use, trying ${port + 1}...`);
      startListening(port + 1);
      return;
    }
    console.error(`Failed to start Swagger UI on http://${HOST}:${port}: ${err.message}`);
    process.exit(1);
  });

  server.listen(port, HOST, () => {
    console.log(`Swagger UI running at http://${HOST}:${port}`);
    console.log(`Serving OpenAPI spec from ${BUNDLED_SPEC_PATH}`);
  });
}

startListening(INITIAL_PORT);

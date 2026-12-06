import { fileURLToPath } from "node:url";
import { installEdge } from "./edge.mjs";
await installEdge({ endpoint: process.env.APPWRITE_ENDPOINT, projectId: process.env.APPWRITE_PROJECT_ID,
  apiKey: process.env.EDGEZ_EDGE_API_KEY || process.env.APPWRITE_API_KEY,
  root: fileURLToPath(new URL("../", import.meta.url)), image: process.env.ERPNEXT_IMAGE,
  domain: process.env.ERPNEXT_DOMAIN });

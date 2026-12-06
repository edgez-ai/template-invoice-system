import { configureClient } from "./appwrite.mjs";
import { installAuth } from "./auth.mjs";
import { installDatabase } from "./database.mjs";
import { installStorage } from "./storage.mjs";
import { installFunction } from "./function.mjs";
import { installSite } from "./site.mjs";

configureClient();
installAuth();
installDatabase();
installStorage();
installFunction();
installSite();
if (process.env.EDGEZ_DEPLOY_EDGE === "1") {
  const { installEdge } = await import("./edge.mjs");
  const { config, rootDir } = await import("./appwrite.mjs");
  await installEdge({ endpoint: config.endpoint, projectId: config.projectId,
    apiKey: process.env.EDGEZ_EDGE_API_KEY || config.apiKey, root: rootDir,
    image: process.env.ERPNEXT_IMAGE, domain: process.env.ERPNEXT_DOMAIN });
}
console.log("Invoice System infrastructure is installed.");

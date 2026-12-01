// Génère les captures d'écran RÉELLES de la documentation (docs/screenshots/).
// Lancer : CAPTURE=1 npx playwright test e2e/screenshots.spec.ts
// Prérequis : application démarrée avec les données de démonstration (python -m app.cli seed-demo).
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(here, "../../docs/screenshots");
const SAMPLES = path.resolve(here, "../../sample-data");
const shot = async (page: Page, name: string) => page.screenshot({ path: path.join(OUT, `${name}.png`) });

test.skip(!process.env.CAPTURE, "Définir CAPTURE=1 pour régénérer les captures d'écran");
test.describe.configure({ mode: "serial" });

async function login(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Adresse e-mail").fill(email);
  await page.getByLabel("Mot de passe").fill(password);
  await page.getByRole("button", { name: "Se connecter" }).click();
  await expect(page.getByRole("navigation", { name: "Navigation principale" })).toBeVisible();
}

test("captures de l'interface (français)", async ({ page }) => {
  fs.mkdirSync(OUT, { recursive: true });
  await page.goto("/login");
  await shot(page, "01-connexion");

  await login(page, "demo@docuscan.local", "Demo-Passw0rd!");
  await expect(page.locator(".card-value").first()).toBeVisible();
  await shot(page, "02-tableau-de-bord");

  await page.goto("/upload");
  await page.setInputFiles("#file-input", [
    { name: "virus.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ") },
    { name: "courrier-administratif.png", mimeType: "image/png", buffer: fs.readFileSync(path.join(SAMPLES, "courrier-administratif.png")) },
  ]);
  await expect(page.locator(".upload-item")).toHaveCount(2);
  await shot(page, "03-import");

  await page.goto("/documents");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await shot(page, "04-bibliotheque");

  await page.goto("/search?q=coefficient%20de%20frottement");
  await expect(page.locator("li.result mark").first()).toBeVisible();
  await shot(page, "05-recherche-resultats");
  await page.locator("li.result", { hasText: "cours-physique-scan.pdf" }).getByRole("link", { name: /ouvrir à la page 4/i }).click();
  await expect(page.locator("pre.page-text mark").first()).toBeVisible();
  await shot(page, "06-document-page-4");

  await page.goto("/search?q=xylophone");
  await expect(page.getByRole("heading", { name: /aucun résultat/i })).toBeVisible();
  await shot(page, "07-recherche-vide");

  await page.goto("/documents?status=failed");
  await page.getByRole("link", { name: "fichier-corrompu.pdf" }).first().click();
  await expect(page.getByText("Le traitement a échoué")).toBeVisible();
  await shot(page, "08-document-en-echec");

  await page.getByRole("button", { name: /switch the interface to english/i }).click();
  await page.goto("/search?q=budget%20allocation");
  await expect(page.locator("li.result mark").first()).toBeVisible();
  await shot(page, "09-interface-anglais");
  await page.getByRole("button", { name: /passer l.interface en français/i }).click();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/documents");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await shot(page, "10-mobile-bibliotheque");
  await page.setViewportSize({ width: 1366, height: 900 });

  await page.getByRole("button", { name: "Se déconnecter" }).click();
  await login(page, process.env.E2E_ADMIN_EMAIL || "admin@docuscan.local", process.env.E2E_ADMIN_PASSWORD || "");
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Vue d'ensemble", exact: false }).or(page.getByText("Utilisateurs actifs"))).toBeVisible();
  await shot(page, "11-admin-vue-ensemble");
  await page.goto("/admin/users");
  await expect(page.getByRole("table")).toBeVisible();
  await shot(page, "12-admin-utilisateurs");
  await page.goto("/admin/settings");
  await expect(page.getByLabel(/taille maximale d'un fichier/i)).toBeVisible();
  await shot(page, "13-admin-parametres");
  await page.goto("/admin/audit");
  await expect(page.getByRole("table")).toBeVisible();
  await shot(page, "14-admin-audit");
});

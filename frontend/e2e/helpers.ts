import { expect, type Page } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

export const SAMPLES = path.resolve(here, "../../sample-data");
export const PASSWORD = "E2e-Passw0rd-123";

export async function register(page: Page, email: string): Promise<void> {
  await page.goto("/register");
  await page.getByLabel(/adresse e-mail|email address/i).fill(email);
  await page.getByLabel(/^mot de passe|^password/i).fill(PASSWORD);
  await page.getByRole("button", { name: /créer mon compte|create my account/i }).click();
  await expect(page.getByRole("navigation", { name: /navigation principale|main navigation/i })).toBeVisible();
}

export async function login(page: Page, email: string, password: string): Promise<void> {
  await page.goto("/login");
  await page.getByLabel(/adresse e-mail|email address/i).fill(email);
  await page.getByLabel(/^mot de passe|^password/i).fill(password);
  await page.getByRole("button", { name: /se connecter|sign in/i }).click();
  await expect(page.getByRole("navigation", { name: /navigation principale|main navigation/i })).toBeVisible();
}

export async function uploadFiles(page: Page, files: string[], lang?: string): Promise<void> {
  await page.goto("/upload");
  await page.setInputFiles("#file-input", files.map((f) => path.join(SAMPLES, f)));
  if (lang) await page.selectOption("#ocr-lang", lang);
  await page.getByRole("button", { name: /lancer l'import|start upload/i }).click();
  await expect(page.locator("li.upload-done")).toHaveCount(files.length);
}

export async function waitAllProcessed(page: Page): Promise<void> {
  await page.goto("/documents");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  // La bibliothèque se rafraîchit seule tant que des documents sont en cours de traitement.
  await expect(page.locator("tbody .badge-pending, tbody .badge-processing")).toHaveCount(0, { timeout: 90_000 });
}

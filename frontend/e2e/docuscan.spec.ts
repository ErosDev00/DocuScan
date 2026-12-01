import { expect, test } from "@playwright/test";
import { login, register, uploadFiles, waitAllProcessed } from "./helpers";

const unique = () => `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.org`;

test.describe("parcours utilisateur", () => {
  test("T-001/T-002/T-004 : import, traitement, recherche et ouverture à la bonne page", async ({ page }) => {
    await register(page, unique());
    await uploadFiles(page, ["cours-physique-texte.pdf", "cours-physique-scan.pdf", "courrier-administratif.png"]);
    await waitAllProcessed(page);
    await expect(page.getByRole("link", { name: "cours-physique-scan.pdf" })).toBeVisible();
    await expect(page.locator("tbody .badge-completed").first()).toContainText("Terminé");

    await page.getByRole("searchbox", { name: /rechercher dans mes documents/i }).first().fill("coefficient de frottement");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/search\?q=/);
    const scanResult = page.locator("li.result", { hasText: "cours-physique-scan.pdf" });
    await expect(scanResult.locator("mark").first()).toBeVisible();
    await expect(scanResult).toContainText("Page 4");
    await scanResult.getByRole("link", { name: /ouvrir à la page 4/i }).click();
    await expect(page).toHaveURL(/\/documents\/.+page=4/);
    await expect(page.locator("pre.page-text mark").first()).toBeVisible();
  });

  test("T-005 : un autre utilisateur ne voit ni les documents ni les résultats", async ({ page, browser }) => {
    await register(page, unique());
    await uploadFiles(page, ["courrier-administratif.png"]);
    await waitAllProcessed(page);
    await page.goto("/documents");
    const href = await page.getByRole("link", { name: "courrier-administratif.png" }).first().getAttribute("href");

    const other = await browser.newContext();
    const p2 = await other.newPage();
    await register(p2, unique());
    await p2.goto(href!);
    await expect(p2.getByText(/n'existe pas ou n'est pas accessible/i)).toBeVisible();
    await p2.goto("/search?q=DOSSIER-2026-0457");
    await expect(p2.getByRole("heading", { name: /aucun résultat/i })).toBeVisible();
    await other.close();
  });

  test("T-009 : recherche sans résultat affiche des suggestions", async ({ page }) => {
    await register(page, unique());
    await page.goto("/search?q=xylophone");
    await expect(page.getByRole("heading", { name: /aucun résultat pour « xylophone »/i })).toBeVisible();
    await expect(page.getByText(/vérifiez l'orthographe/i)).toBeVisible();
  });

  test("T-003/T-006 : fichier refusé côté client ; PDF corrompu affiché en échec avec relance", async ({ page }) => {
    await register(page, unique());
    await page.goto("/upload");
    await page.setInputFiles("#file-input", { name: "virus.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ") });
    await expect(page.getByText(/format non pris en charge/i)).toBeVisible();
    await uploadFiles(page, ["fichier-corrompu.pdf"]);
    await waitAllProcessed(page);
    await expect(page.locator("tbody .badge-failed").first()).toHaveText("Échec");
    await expect(page.getByText(/endommagé ou illisible/i).first()).toBeVisible();
    await page.getByRole("link", { name: "fichier-corrompu.pdf" }).click();
    await expect(page.getByRole("button", { name: /relancer le traitement/i })).toBeVisible();
  });

  test("T-007 : la suppression retire le document de la bibliothèque et de la recherche", async ({ page }) => {
    await register(page, unique());
    await uploadFiles(page, ["annual-report-en.jpg"], "eng");
    await waitAllProcessed(page);
    await page.goto("/search?q=budget%20allocation");
    await expect(page.locator("li.result")).toHaveCount(1);
    await page.goto("/documents");
    await page.getByRole("button", { name: /supprimer annual-report-en.jpg/i }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Supprimer" }).click();
    await expect(page.getByText("Aucun document pour l'instant.")).toBeVisible();
    await page.goto("/search?q=budget%20allocation");
    await expect(page.getByRole("heading", { name: /aucun résultat/i })).toBeVisible();
  });
});

test.describe("bilinguisme", () => {
  test("la langue bascule sans rechargement et reste mémorisée après rechargement", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: "Connexion" })).toBeVisible();
    await page.getByRole("button", { name: /switch the interface to english/i }).click();
    await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await page.reload();
    await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
    await register(page, unique());
    await expect(page.getByRole("link", { name: "Library" })).toBeVisible();
    await page.getByRole("button", { name: /passer l'interface en français/i }).click();
    await expect(page.getByRole("link", { name: "Bibliothèque" })).toBeVisible();
  });

  test("les messages d'erreur du serveur suivent la langue choisie", async ({ page }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: /switch the interface to english/i }).click();
    await page.getByLabel("Email address").fill("inconnu@example.org");
    await page.getByLabel("Password").fill("Mauvais-mot-de-passe-1");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("alert")).toHaveText("Incorrect credentials.");
    await page.getByRole("button", { name: /passer l'interface en français/i }).click();
    await page.getByRole("button", { name: "Se connecter" }).click();
    await expect(page.getByRole("alert")).toHaveText("Identifiants incorrects.");
  });
});

test.describe("administration", () => {
  test("l'administrateur voit la supervision, les utilisateurs et l'audit ; un utilisateur standard est refusé", async ({ page }) => {
    const email = process.env.E2E_ADMIN_EMAIL || "admin@docuscan.local";
    const password = process.env.E2E_ADMIN_PASSWORD || "";
    await login(page, email, password);
    await page.getByRole("link", { name: "Administration" }).click();
    await expect(page.getByRole("heading", { name: "Administration" })).toBeVisible();
    await expect(page.getByText(/n'affiche jamais le contenu ni les noms/i)).toBeVisible();
    await page.getByRole("link", { name: "Utilisateurs" }).click();
    await expect(page.getByRole("table")).toContainText("demo@docuscan.local");
    await page.getByRole("link", { name: "Journal d'audit" }).click();
    await expect(page.getByRole("table")).toContainText("auth.login");
    await page.getByRole("link", { name: "Paramètres" }).click();
    await expect(page.getByLabel(/taille maximale d'un fichier/i)).toBeVisible();

    const other = await page.context().browser()!.newContext();
    const p2 = await other.newPage();
    await register(p2, unique());
    await p2.goto("/admin");
    await expect(p2.getByRole("heading", { name: "Accès refusé" })).toBeVisible();
    await other.close();
  });
});

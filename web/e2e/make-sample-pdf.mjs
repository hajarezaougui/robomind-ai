// Generates a French 3-page PDF via Chromium (HTML -> PDF), like most "generated" PDFs: repeated header/footer, tables, bullets.
// Content is ILLUSTRATIVE test data, not an official datasheet.
import path from "node:path"; import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";
const here = path.dirname(fileURLToPath(import.meta.url));
const chromium = process.env.CHROME_PATH ? null : (await import("@sparticuz/chromium")).default;
const browser = await puppeteer.launch({ args: [...(chromium?.args ?? []), "--no-sandbox"], executablePath: process.env.CHROME_PATH ?? (await chromium.executablePath()), headless: "shell" });
const html = `<html lang="fr"><body style="font-family:Arial;font-size:13px;line-height:1.5">
<div style="text-align:center;margin-top:60px"><h1 style="font-size:34px;margin:0">Dossier technique</h1>
<h2 style="font-size:26px;color:#1d4ed8;margin:8px 0">Hiwonder JetArm</h2>
<p style="font-size:15px">Bras robotique intelligent à 6 axes avec vision 3D et intelligence artificielle embarquée</p></div>
<h3>1. Présentation générale</h3>
<p>Le <b>Hiwonder JetArm</b> est un bras robotique éducatif et de recherche piloté par un ordinateur embarqué de la famille NVIDIA Jetson. Il combine une structure à six degrés de liberté, une caméra de profondeur et des modèles d'intelligence artificielle pour la vision, la saisie d'objets et l'interaction vocale.</p>
<h3>Fiche d'identité</h3>
<table border="1" cellpadding="6" style="border-collapse:collapse;width:100%"><tr><td>Nom du robot</td><td>Hiwonder JetArm</td></tr><tr><td>Modèle</td><td>JetArm (kit complet avec caméra de profondeur)</td></tr><tr><td>Fabricant</td><td>Hiwonder</td></tr><tr><td>Type</td><td>Bras manipulateur à 6 degrés de liberté</td></tr><tr><td>Système</td><td>Ubuntu et ROS 2</td></tr></table>
<p style="page-break-after:always"></p>
<h3>2. Fonctionnalités principales</h3>
<ul><li>Cinématique inverse et planification de trajectoires avec MoveIt.</li><li>Vision 3D : reconnaissance, localisation et suivi d'objets.</li><li>Saisie, tri et empilage automatiques d'objets de couleurs différentes.</li><li>Interaction vocale grâce à un grand modèle de langage embarqué ou en ligne.</li><li>Contrôle à distance depuis une application mobile et un ordinateur.</li><li>Simulation dans Gazebo et visualisation dans RViz.</li></ul>
<h3>3. Architecture logicielle</h3>
<p>Le système repose sur ROS 2. Les nœuds de perception traitent les images de la caméra, le nœud de planification calcule les trajectoires et le contrôleur envoie les consignes aux servomoteurs par bus série.</p>
<p style="page-break-after:always"></p>
<h3>4. Caractéristiques techniques</h3>
<table border="1" cellpadding="6" style="border-collapse:collapse;width:100%"><tr><th>Paramètre</th><th>Valeur</th></tr><tr><td>Degrés de liberté</td><td>6</td></tr><tr><td>Charge utile</td><td>500 g</td></tr><tr><td>Portée maximale</td><td>0,6 m</td></tr><tr><td>Tension d'alimentation</td><td>12 V</td></tr><tr><td>Calculateur</td><td>NVIDIA Jetson Orin Nano</td></tr><tr><td>Communication</td><td>Wi-Fi, Bluetooth, USB</td></tr></table>
<h3>5. Maintenance et sécurité</h3>
<p>Mettre le robot hors tension avant tout démontage. Vérifier le serrage des vis des articulations tous les trois mois. Ne jamais dépasser la charge utile de 500 g.</p>
<h3>6. Conclusion</h3>
<p>Le JetArm est adapté à l'enseignement de la robotique, à la vision par ordinateur et aux démonstrations d'intelligence artificielle.</p>
<p style="color:#888;font-size:10px">Document d'exemple pour tests — valeurs illustratives.</p></body></html>`;
const page = await browser.newPage(); await page.setContent(html);
await page.pdf({ path: process.argv[2] ?? path.resolve(here, "../../data/sample_docs/Dossier_technique_JetArm_demo.pdf"), format: "A4", margin: { top: "70px", bottom: "60px", left: "50px", right: "50px" },
  displayHeaderFooter: true, headerTemplate: '<div style="font-size:9px;width:100%;text-align:center;color:#666">Dossier technique — Hiwonder JetArm</div>',
  footerTemplate: '<div style="font-size:9px;width:100%;text-align:center;color:#666">Page <span class="pageNumber"></span> / <span class="totalPages"></span></div>' });
await browser.close();

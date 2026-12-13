// Path: assets/plates.mjs
/**
 * Topic-neutral, high-contrast Visual Plate resolver & SVG backdrop generator for The Redacted Files.
 * 1) Checks repo/assets/scenes/ for custom scene images (.png, .jpg, .jpeg, .webp)
 * 2) Falls back to clean, text-free procedural SVG plates in cache/plates/ so compositor.html
 *    can render real case-specific facts, coordinates, timelines, and evidence directly on top.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;

const CACHE_VERSION = 'v8-dynamic-case-canvas';
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const CUSTOM_SCENES_DIR = path.resolve(__dirname, 'scenes');
const IMAGE_EXT_PRIORITY = ['.png', '.webp', '.jpg', '.jpeg'];

function commonDefs() {
  return `
  <defs>
    <linearGradient id="deepSlate" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#07111f"/>
      <stop offset="50%" stop-color="#0e2038"/>
      <stop offset="100%" stop-color="#07101d"/>
    </linearGradient>
    <linearGradient id="topoBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#081d2e"/>
      <stop offset="55%" stop-color="#0f2f47"/>
      <stop offset="100%" stop-color="#071826"/>
    </linearGradient>
    <linearGradient id="deskSurface" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#171412"/>
      <stop offset="50%" stop-color="#221c18"/>
      <stop offset="100%" stop-color="#120f0d"/>
    </linearGradient>
    <radialGradient id="amberHalo" cx="50%" cy="40%" r="58%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.30"/>
      <stop offset="60%" stop-color="#b45309" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#07111f" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="cyanHalo" cx="50%" cy="40%" r="58%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.28"/>
      <stop offset="60%" stop-color="#0284c7" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#07111f" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="emeraldHalo" cx="50%" cy="42%" r="56%">
      <stop offset="0%" stop-color="#10b981" stop-opacity="0.24"/>
      <stop offset="65%" stop-color="#047857" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#07111f" stop-opacity="0"/>
    </radialGradient>
  </defs>`;
}

function buildDossierDeskSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#deskSurface)"/>
    <circle cx="600" cy="740" r="680" fill="url(#amberHalo)"/>
    <g stroke="#f59e0b" stroke-opacity="0.09" stroke-width="2">
      <line x1="80" y1="320" x2="1120" y2="320"/>
      <line x1="80" y1="1200" x2="1120" y2="1200"/>
      <line x1="120" y1="260" x2="120" y2="1260"/>
      <line x1="1080" y1="260" x2="1080" y2="1260"/>
    </g>
    <rect x="135" y="340" width="930" height="820" rx="16" fill="#1e1b18" stroke="#78716c" stroke-opacity="0.35" stroke-width="3" transform="rotate(-1.5 600 750)"/>
    <rect x="150" y="355" width="900" height="790" rx="14" fill="#292524" stroke="#f59e0b" stroke-opacity="0.45" stroke-width="3"/>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#deepSlate)"/>
    <circle cx="600" cy="740" r="660" fill="url(#cyanHalo)"/>
    <g stroke="#38bdf8" stroke-opacity="0.14" stroke-width="2">
      <line x1="0" y1="360" x2="1200" y2="360"/>
      <line x1="0" y1="560" x2="1200" y2="560"/>
      <line x1="0" y1="760" x2="1200" y2="760"/>
      <line x1="0" y1="960" x2="1200" y2="960"/>
      <line x1="0" y1="1160" x2="1200" y2="1160"/>
      <line x1="240" y1="240" x2="240" y2="1260"/>
      <line x1="600" y1="240" x2="600" y2="1260"/>
      <line x1="960" y1="240" x2="960" y2="1260"/>
    </g>
    <circle cx="600" cy="720" r="340" fill="none" stroke="#38bdf8" stroke-opacity="0.22" stroke-width="2.5"/>
    <circle cx="600" cy="720" r="220" fill="none" stroke="#f59e0b" stroke-opacity="0.24" stroke-dasharray="14 10" stroke-width="2.5"/>
  </svg>`;
}

function buildReconNightSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#topoBg)"/>
    <circle cx="600" cy="720" r="650" fill="url(#amberHalo)"/>
    <g stroke="#7dd3fc" stroke-opacity="0.16" stroke-width="2">
      <line x1="0" y1="360" x2="1200" y2="360"/>
      <line x1="0" y1="540" x2="1200" y2="540"/>
      <line x1="0" y1="720" x2="1200" y2="720"/>
      <line x1="0" y1="900" x2="1200" y2="900"/>
      <line x1="0" y1="1080" x2="1200" y2="1080"/>
      <line x1="300" y1="240" x2="300" y2="1240"/>
      <line x1="600" y1="240" x2="600" y2="1240"/>
      <line x1="900" y1="240" x2="900" y2="1240"/>
    </g>
    <g fill="none" stroke="#38bdf8" stroke-opacity="0.24" stroke-width="2.5">
      <path d="M160 660 Q360 440 600 500 T1040 640 Q940 890 620 860 T160 660 Z"/>
      <path d="M260 660 Q410 510 600 555 T940 645 Q860 820 615 800 T260 660 Z"/>
      <path d="M370 660 Q470 570 600 600 T830 650 Q780 755 610 745 T370 660 Z"/>
    </g>
  </svg>`;
}

function buildArchiveCorridorSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#deepSlate)"/>
    <circle cx="600" cy="740" r="640" fill="url(#cyanHalo)"/>
    <g stroke="#38bdf8" stroke-opacity="0.12" stroke-width="2">
      <line x1="160" y1="260" x2="160" y2="1220"/>
      <line x1="1040" y1="260" x2="1040" y2="1220"/>
      <line x1="120" y1="480" x2="1080" y2="480"/>
      <line x1="120" y1="740" x2="1080" y2="740"/>
      <line x1="120" y1="1000" x2="1080" y2="1000"/>
    </g>
  </svg>`;
}

function buildEvidenceTableSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#deepSlate)"/>
    <circle cx="600" cy="750" r="650" fill="url(#emeraldHalo)"/>
    <line x1="600" y1="330" x2="600" y2="1150" stroke="#94a3b8" stroke-opacity="0.28" stroke-width="3" stroke-dasharray="12 10"/>
  </svg>`;
}

const PLATE_BUILDERS = {
  dossier_desk: buildDossierDeskSvg,
  war_room_brief: buildWarRoomBriefSvg,
  recon_night: buildReconNightSvg,
  archive_corridor: buildArchiveCorridorSvg,
  evidence_table: buildEvidenceTableSvg,
};

function findCustomSceneAsset(plateName) {
  if (!fs.existsSync(CUSTOM_SCENES_DIR)) return null;
  for (const ext of IMAGE_EXT_PRIORITY) {
    const candidate = path.join(CUSTOM_SCENES_DIR, `${plateName}${ext}`);
    if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
      return candidate;
    }
  }
  return null;
}

/**
 * Resolve each plate to a custom scene image in assets/scenes/ when available,
 * or generate/cache a clean fallback SVG backdrop in cacheDir. Returns { name: filePath }.
 */
export function ensurePlatesCached(cacheDir) {
  fs.mkdirSync(cacheDir, { recursive: true });
  const versionFile = path.join(cacheDir, '.plate_version');
  const staleVersion =
    !fs.existsSync(versionFile) || fs.readFileSync(versionFile, 'utf-8').trim() !== CACHE_VERSION;

  const platePaths = {};
  for (const [name, builder] of Object.entries(PLATE_BUILDERS)) {
    const customAsset = findCustomSceneAsset(name);
    if (customAsset) {
      platePaths[name] = customAsset;
      continue;
    }

    const outPath = path.join(cacheDir, `${name}.svg`);
    if (staleVersion || !fs.existsSync(outPath)) {
      fs.writeFileSync(outPath, builder(), 'utf-8');
    }
    platePaths[name] = outPath;
  }

  if (staleVersion) {
    fs.writeFileSync(versionFile, CACHE_VERSION, 'utf-8');
  }
  return platePaths;
}

// Path: assets/plates.mjs
/**
 * Full-bleed atmospheric & narrative scene plates for The Redacted Files.
 * 1) Uses custom images in assets/scenes/<plate>.(png|jpg|jpeg|webp) when present.
 * 2) Otherwise generates rich, layered full-screen scenes without box/card clutter.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;

const CACHE_VERSION = 'v10-dc-comic-ink';
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const CUSTOM_SCENES_DIR = path.resolve(__dirname, 'scenes');
const IMAGE_EXT_PRIORITY = ['.png', '.webp', '.jpg', '.jpeg'];

function defs() {
  return `
  <defs>
    <linearGradient id="skyNocturne" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#050b14"/>
      <stop offset="55%" stop-color="#0d1e36"/>
      <stop offset="100%" stop-color="#152c4a"/>
    </linearGradient>
    <linearGradient id="alpineMist" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#09192b"/>
      <stop offset="50%" stop-color="#173854"/>
      <stop offset="100%" stop-color="#244b69"/>
    </linearGradient>
    <linearGradient id="amberSpotlight" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#26190d"/>
      <stop offset="55%" stop-color="#17120e"/>
      <stop offset="100%" stop-color="#090b10"/>
    </linearGradient>
    <radialGradient id="lampBeam" cx="50%" cy="42%" r="55%">
      <stop offset="0%" stop-color="#fbbf24" stop-opacity="0.34"/>
      <stop offset="60%" stop-color="#d97706" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#050b14" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="iceGlow" cx="50%" cy="45%" r="55%">
      <stop offset="0%" stop-color="#7dd3fc" stop-opacity="0.28"/>
      <stop offset="65%" stop-color="#0284c7" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#050b14" stop-opacity="0"/>
    </radialGradient>
  </defs>`;
}

function buildDossierDeskSvg() {
  // Warm archive spotlight scene with subtle manuscript texture & compass/lens silhouette
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${defs()}
    <rect width="1200" height="2100" fill="url(#amberSpotlight)"/>
    <circle cx="600" cy="820" r="760" fill="url(#lampBeam)"/>
    <g stroke="#fbbf24" stroke-opacity="0.08" stroke-width="2">
      <line x1="0" y1="540" x2="1200" y2="540"/><line x1="0" y1="840" x2="1200" y2="840"/><line x1="0" y1="1140" x2="1200" y2="1140"/>
      <line x1="300" y1="200" x2="300" y2="1500"/><line x1="600" y1="200" x2="600" y2="1500"/><line x1="900" y1="200" x2="900" y2="1500"/>
    </g>
    <circle cx="600" cy="860" r="320" fill="none" stroke="#fbbf24" stroke-opacity="0.16" stroke-width="2"/>
    <circle cx="600" cy="860" r="210" fill="none" stroke="#f59e0b" stroke-opacity="0.20" stroke-dasharray="12 10" stroke-width="2.5"/>
    <polygon points="600,580 622,860 600,890 578,860" fill="#fbbf24" fill-opacity="0.28"/>
    <polygon points="600,1140 622,860 600,830 578,860" fill="#94a3b8" fill-opacity="0.22"/>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  // Deep command/field scene with horizon & converging light beams
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${defs()}
    <rect width="1200" height="2100" fill="url(#skyNocturne)"/>
    <circle cx="600" cy="760" r="740" fill="url(#iceGlow)"/>
    <polygon points="600,260 120,1320 1080,1320" fill="#38bdf8" fill-opacity="0.06"/>
    <g stroke="#38bdf8" stroke-opacity="0.14" stroke-width="2">
      <line x1="0" y1="480" x2="1200" y2="480"/><line x1="0" y1="740" x2="1200" y2="740"/><line x1="0" y1="1000" x2="1200" y2="1000"/>
      <path d="M0 1240 Q600 1120 1200 1240" fill="none"/>
    </g>
    <path d="M-60 1260 L260 890 L520 1060 L820 820 L1260 1240 L1260 1650 L-60 1650 Z" fill="#0b192c"/>
    <path d="M-60 1320 L340 970 L640 1130 L960 910 L1260 1310 L1260 1700 L-60 1700 Z" fill="#10243d"/>
  </svg>`;
}

function buildReconNightSvg() {
  // Gothic rooftop gargoyle & caped silhouette facing crimson lightning storm (reference photo look)
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${defs()}
    <rect width="1200" height="2100" fill="url(#skyNocturne)"/>
    <circle cx="720" cy="540" r="560" fill="url(#lampBeam)"/>
    <path d="M720 490 L520 260 M720 490 L980 240 M720 510 L620 980" stroke="#dc2626" stroke-width="18" stroke-linecap="round" opacity="0.65" fill="none"/>
    <path d="M720 490 L520 260 M720 490 L980 240 M720 510 L620 980" stroke="#fef08a" stroke-width="6" stroke-linecap="round" fill="none"/>
    <polygon points="620,680 650,480 600,410 675,370 720,310 765,370 840,410 790,480 820,680" fill="#0b0e16" stroke="#fde047" stroke-width="3"/>
    <path d="M0 1420 L0 1050 L180 1050 L240 820 L300 1050 L480 1050 L480 1190 L690 1190 L760 880 L830 1190 L1030 1190 L1030 1010 L1200 1010 L1200 1650 L0 1650 Z" fill="#0d1522" stroke="#030508" stroke-width="5"/>
    <polygon points="0,1410 510,1620 440,2100 0,2100" fill="#06090f" stroke="#1e293b" stroke-width="4"/>
    <path d="M220 1590 L210 1380 L250 1300 L290 1300 L330 1385 L310 1590 Z" fill="#05070c" stroke="#fde047" stroke-width="2.5"/>
    <path d="M210 1385 L55 1510 L120 1595 L235 1545 Z" fill="#080c14" stroke="#020306" stroke-width="3"/>
  </svg>`;
}

function buildArchiveCorridorSvg() {
  // Depth corridor / time-shift perspective lines
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${defs()}
    <rect width="1200" height="2100" fill="url(#skyNocturne)"/>
    <circle cx="600" cy="820" r="700" fill="url(#lampBeam)"/>
    <g stroke="#38bdf8" stroke-opacity="0.16" stroke-width="2">
      <line x1="600" y1="820" x2="0" y2="240"/>
      <line x1="600" y1="820" x2="1200" y2="240"/>
      <line x1="600" y1="820" x2="0" y2="1420"/>
      <line x1="600" y1="820" x2="1200" y2="1420"/>
    </g>
    <rect x="340" y="540" width="520" height="560" fill="none" stroke="#38bdf8" stroke-opacity="0.22" stroke-width="3"/>
    <rect x="460" y="640" width="280" height="360" fill="none" stroke="#fbbf24" stroke-opacity="0.26" stroke-width="2.5"/>
  </svg>`;
}

function buildEvidenceTableSvg() {
  // Dual-beam contrast backdrop for forensic / two-side comparison
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${defs()}
    <rect width="1200" height="2100" fill="url(#skyNocturne)"/>
    <circle cx="340" cy="780" r="520" fill="url(#iceGlow)"/>
    <circle cx="860" cy="780" r="520" fill="url(#lampBeam)"/>
    <line x1="600" y1="320" x2="600" y2="1260" stroke="#e2e8f0" stroke-opacity="0.18" stroke-width="2" stroke-dasharray="10 10"/>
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

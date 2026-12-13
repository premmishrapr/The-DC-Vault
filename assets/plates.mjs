// Path: assets/plates.mjs
/**
 * Hybrid Case-File & Visual Plate resolver + SVG fallback generator for The Redacted Files.
 * 1) Checks repo/assets/scenes/ for custom scene images (.png, .jpg, .jpeg, .webp)
 * 2) Falls back to cached procedural SVG plates in cache/plates/ if no custom image exists.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;

const CACHE_VERSION = 'v5-archive-masterpiece';
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const CUSTOM_SCENES_DIR = path.resolve(__dirname, 'scenes');
const IMAGE_EXT_PRIORITY = ['.png', '.webp', '.jpg', '.jpeg'];

function commonDefs() {
  return `
  <defs>
    <linearGradient id="archiveSlate" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0b172a"/>
      <stop offset="52%" stop-color="#13263f"/>
      <stop offset="100%" stop-color="#091322"/>
    </linearGradient>
    <linearGradient id="parchmentSheet" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#f8f4e8"/>
      <stop offset="60%" stop-color="#efe7d2"/>
      <stop offset="100%" stop-color="#e3d7ba"/>
    </linearGradient>
    <linearGradient id="mapOcean" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0e2942"/>
      <stop offset="55%" stop-color="#163b5c"/>
      <stop offset="100%" stop-color="#0b2036"/>
    </linearGradient>
    <radialGradient id="amberBeacon" cx="50%" cy="38%" r="58%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.34"/>
      <stop offset="60%" stop-color="#d97706" stop-opacity="0.11"/>
      <stop offset="100%" stop-color="#0b172a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="cyanSignal" cx="50%" cy="40%" r="58%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.32"/>
      <stop offset="60%" stop-color="#0284c7" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#0b172a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="emeraldClearance" cx="50%" cy="42%" r="56%">
      <stop offset="0%" stop-color="#34d399" stop-opacity="0.28"/>
      <stop offset="65%" stop-color="#059669" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#0b172a" stop-opacity="0"/>
    </radialGradient>
  </defs>`;
}

function buildDossierDeskSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#archiveSlate)"/>
    <circle cx="600" cy="760" r="640" fill="url(#amberBeacon)"/>
    <rect x="92" y="290" width="1016" height="860" rx="14" fill="url(#parchmentSheet)" stroke="#94a3b8" stroke-width="4" transform="rotate(-1.5 600 720)"/>
    <line x1="170" y1="430" x2="960" y2="430" stroke="#475569" stroke-width="5"/>
    <line x1="170" y1="485" x2="780" y2="485" stroke="#64748b" stroke-width="4" stroke-dasharray="14 10"/>
    <rect x="170" y="545" width="380" height="250" rx="8" fill="#dbeafe" stroke="#1e3a8a" stroke-width="3"/>
    <rect x="595" y="545" width="420" height="110" rx="8" fill="#fef3c7" stroke="#b45309" stroke-width="3"/>
    <rect x="595" y="685" width="420" height="110" rx="8" fill="#e2e8f0" stroke="#334155" stroke-width="3"/>
    <rect x="170" y="845" width="845" height="220" rx="8" fill="#ffffff" fill-opacity="0.72" stroke="#94a3b8" stroke-width="2.5"/>
    <line x1="215" y1="905" x2="965" y2="905" stroke="#94a3b8" stroke-width="4"/>
    <line x1="215" y1="955" x2="910" y2="955" stroke="#94a3b8" stroke-width="4"/>
    <line x1="215" y1="1005" x2="840" y2="1005" stroke="#94a3b8" stroke-width="4"/>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#archiveSlate)"/>
    <circle cx="600" cy="740" r="650" fill="url(#cyanSignal)"/>
    <g stroke="#38bdf8" stroke-opacity="0.16" stroke-width="2">
      <line x1="120" y1="320" x2="1080" y2="320"/>
      <line x1="120" y1="520" x2="1080" y2="520"/>
      <line x1="120" y1="720" x2="1080" y2="720"/>
      <line x1="120" y1="920" x2="1080" y2="920"/>
      <line x1="120" y1="1120" x2="1080" y2="1120"/>
      <line x1="300" y1="260" x2="300" y2="1180"/>
      <line x1="600" y1="260" x2="600" y2="1180"/>
      <line x1="900" y1="260" x2="900" y2="1180"/>
    </g>
    <rect x="105" y="330" width="465" height="360" rx="12" fill="#0f2942" stroke="#38bdf8" stroke-width="3"/>
    <rect x="610" y="330" width="485" height="360" rx="12" fill="#132c46" stroke="#f59e0b" stroke-width="3"/>
    <rect x="105" y="730" width="990" height="390" rx="12" fill="#0d2238" stroke="#38bdf8" stroke-width="3"/>
    <circle cx="338" cy="510" r="115" fill="none" stroke="#38bdf8" stroke-width="3"/>
    <circle cx="338" cy="510" r="62" fill="none" stroke="#f59e0b" stroke-width="2.5" stroke-dasharray="10 8"/>
  </svg>`;
}

function buildReconNightSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#mapOcean)"/>
    <circle cx="620" cy="760" r="620" fill="url(#amberBeacon)"/>
    <g stroke="#7dd3fc" stroke-opacity="0.16" stroke-width="2">
      <path d="M80 380 Q420 340 760 400 T1120 370" fill="none"/>
      <path d="M80 560 Q450 510 790 580 T1120 550" fill="none"/>
      <path d="M80 740 Q420 790 760 720 T1120 760" fill="none"/>
      <path d="M80 920 Q460 880 780 950 T1120 910" fill="none"/>
    </g>
    <polygon points="150,430 430,360 540,540 460,790 210,740 120,570" fill="#1e3a5f" stroke="#38bdf8" stroke-width="3.5"/>
    <polygon points="640,460 990,410 1070,640 920,880 690,820 600,630" fill="#1b3554" stroke="#f59e0b" stroke-width="3.5"/>
    <path d="M310 560 C480 440, 690 500, 860 660" fill="none" stroke="#f59e0b" stroke-width="7" stroke-dasharray="18 10" stroke-linecap="round"/>
    <circle cx="310" cy="560" r="18" fill="#38bdf8" stroke="#ffffff" stroke-width="4"/>
    <circle cx="860" cy="660" r="22" fill="#f59e0b" stroke="#ffffff" stroke-width="4"/>
  </svg>`;
}

function buildArchiveCorridorSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#archiveSlate)"/>
    <circle cx="600" cy="760" r="610" fill="url(#cyanSignal)"/>
    <line x1="220" y1="340" x2="220" y2="1160" stroke="#38bdf8" stroke-width="6"/>
    <line x1="220" y1="440" x2="980" y2="440" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="2"/>
    <line x1="220" y1="680" x2="980" y2="680" stroke="#f59e0b" stroke-opacity="0.35" stroke-width="2"/>
    <line x1="220" y1="920" x2="980" y2="920" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="2"/>
    <circle cx="220" cy="440" r="16" fill="#38bdf8" stroke="#ffffff" stroke-width="3"/>
    <rect x="275" y="385" width="705" height="115" rx="10" fill="#132a46" stroke="#38bdf8" stroke-width="2.5"/>
    <circle cx="220" cy="680" r="18" fill="#f59e0b" stroke="#ffffff" stroke-width="3"/>
    <rect x="275" y="625" width="705" height="115" rx="10" fill="#1b293b" stroke="#f59e0b" stroke-width="2.5"/>
    <circle cx="220" cy="920" r="16" fill="#38bdf8" stroke="#ffffff" stroke-width="3"/>
    <rect x="275" y="865" width="705" height="115" rx="10" fill="#132a46" stroke="#38bdf8" stroke-width="2.5"/>
  </svg>`;
}

function buildEvidenceTableSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#archiveSlate)"/>
    <circle cx="600" cy="780" r="640" fill="url(#emeraldClearance)"/>
    <rect x="90" y="320" width="485" height="820" rx="14" fill="#0f253d" stroke="#38bdf8" stroke-width="3.5"/>
    <rect x="625" y="320" width="485" height="820" rx="14" fill="#231f20" stroke="#f59e0b" stroke-width="3.5"/>
    <line x1="135" y1="490" x2="530" y2="490" stroke="#38bdf8" stroke-opacity="0.4" stroke-width="2"/>
    <line x1="670" y1="490" x2="1065" y2="490" stroke="#f59e0b" stroke-opacity="0.4" stroke-width="2"/>
    <rect x="135" y="535" width="395" height="220" rx="8" fill="#163556"/>
    <rect x="670" y="535" width="395" height="220" rx="8" fill="#36291c"/>
    <rect x="135" y="795" width="395" height="290" rx="8" fill="#132c48"/>
    <rect x="670" y="795" width="395" height="290" rx="8" fill="#2d2218"/>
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
 * or generate/cache a fallback SVG plate in cacheDir. Returns { name: filePath }.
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

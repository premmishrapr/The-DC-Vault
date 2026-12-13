// Path: assets/plates.mjs
/**
 * Rich, detailed Case-File, Maritime & Archive scene plates for The Redacted Files.
 * 1) Checks repo/assets/scenes/ for custom scene images (.png, .jpg, .jpeg, .webp)
 * 2) Falls back to detailed cached procedural SVG scenes in cache/plates/.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;

const CACHE_VERSION = 'v6-rich-scenes';
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const CUSTOM_SCENES_DIR = path.resolve(__dirname, 'scenes');
const IMAGE_EXT_PRIORITY = ['.png', '.webp', '.jpg', '.jpeg'];

function commonDefs() {
  return `
  <defs>
    <linearGradient id="nightSkyGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#071324"/>
      <stop offset="48%" stop-color="#102847"/>
      <stop offset="100%" stop-color="#193a5e"/>
    </linearGradient>
    <linearGradient id="oceanGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0d2b45"/>
      <stop offset="45%" stop-color="#133d5c"/>
      <stop offset="100%" stop-color="#081b2e"/>
    </linearGradient>
    <linearGradient id="sailLight" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#fffbeb"/>
      <stop offset="65%" stop-color="#f3e8c8"/>
      <stop offset="100%" stop-color="#d6c396"/>
    </linearGradient>
    <linearGradient id="hullWood" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#5c3317"/>
      <stop offset="60%" stop-color="#3b1f0d"/>
      <stop offset="100%" stop-color="#211006"/>
    </linearGradient>
    <linearGradient id="deskLeather" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#291d15"/>
      <stop offset="55%" stop-color="#1c140e"/>
      <stop offset="100%" stop-color="#110c08"/>
    </linearGradient>
    <linearGradient id="paperDoc" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#fdfbf2"/>
      <stop offset="65%" stop-color="#f3ead2"/>
      <stop offset="100%" stop-color="#e3d3ae"/>
    </linearGradient>
    <radialGradient id="moonGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fef9c3" stop-opacity="0.95"/>
      <stop offset="35%" stop-color="#fde047" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="amberLamp" cx="50%" cy="45%" r="55%">
      <stop offset="0%" stop-color="#fbbf24" stop-opacity="0.42"/>
      <stop offset="55%" stop-color="#d97706" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#091220" stop-opacity="0"/>
    </radialGradient>
  </defs>`;
}

function drawWaves(baseY = 980) {
  let out = '';
  const waveColors = ['#18496e', '#123857', '#0d2a42', '#091e30', '#061524'];
  for (let i = 0; i < waveColors.length; i += 1) {
    const wy = baseY + i * 95;
    out += `<path d="M-40 ${wy} Q180 ${wy - 28} 380 ${wy + 6} T780 ${wy - 12} T1240 ${wy + 10} L1240 1650 L-40 1650 Z" fill="${waveColors[i]}"/>`;
    out += `<path d="M40 ${wy - 4} Q230 ${wy - 26} 420 ${wy - 2} M660 ${wy - 14} Q880 ${wy - 34} 1120 ${wy - 6}" fill="none" stroke="#bae6fd" stroke-opacity="${(0.32 - i * 0.05).toFixed(2)}" stroke-width="3" stroke-linecap="round"/>`;
  }
  return out;
}

function drawBrigantineShip(cx = 620, cy = 965, scale = 1.0) {
  return `
  <g transform="translate(${cx}, ${cy}) scale(${scale}) rotate(-3)">
    <ellipse cx="0" cy="48" rx="285" ry="26" fill="#04101c" opacity="0.65"/>
    <path d="M-240 10 L235 10 L192 64 L-185 64 Z" fill="url(#hullWood)" stroke="#0f0905" stroke-width="5" stroke-linejoin="round"/>
    <path d="M-228 24 L222 24" stroke="#f59e0b" stroke-width="5"/>
    <line x1="-232" y1="36" x2="212" y2="36" stroke="#fde68a" stroke-width="2" stroke-dasharray="10 8" opacity="0.7"/>
    <line x1="-75" y1="10" x2="-75" y2="-285" stroke="#2c1608" stroke-width="8"/>
    <line x1="65" y1="10" x2="65" y2="-245" stroke="#2c1608" stroke-width="7"/>
    <line x1="225" y1="10" x2="325" y2="-58" stroke="#2c1608" stroke-width="7"/>
    <path d="M-155 -235 Q-75 -258 5 -235 Q-12 -150 -155 -135 Z" fill="url(#sailLight)" stroke="#a89268" stroke-width="3"/>
    <path d="M-175 -118 Q-75 -145 25 -118 Q5 -22 -175 -5 Z" fill="url(#sailLight)" stroke="#a89268" stroke-width="3"/>
    <path d="M-10 -205 Q65 -226 140 -205 Q125 -125 -10 -112 Z" fill="url(#sailLight)" stroke="#a89268" stroke-width="3"/>
    <path d="M-20 -95 Q65 -118 150 -95 Q132 -14 -20 4 Z" fill="url(#sailLight)" stroke="#a89268" stroke-width="3"/>
    <path d="M75 -210 L295 -48 L75 -22 Z" fill="#fef3c7" fill-opacity="0.82" stroke="#cbd5e1" stroke-width="2.5"/>
    <path d="M-75 -285 L-15 -272 L-75 -256 Z" fill="#ef4444"/>
  </g>`;
}

function buildDossierDeskSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#deskLeather)"/>
    <circle cx="600" cy="760" r="680" fill="url(#amberLamp)"/>
    <rect x="120" y="340" width="760" height="860" rx="10" fill="url(#paperDoc)" stroke="#b8a682" stroke-width="4" transform="rotate(-3 500 770)"/>
    <rect x="270" y="390" width="780" height="840" rx="10" fill="url(#paperDoc)" stroke="#c2b08d" stroke-width="4" transform="rotate(2.5 660 810)"/>
    <rect x="350" y="470" width="250" height="195" rx="6" fill="#1e293b" stroke="#475569" stroke-width="5"/>
    <circle cx="475" cy="545" r="34" fill="#fde68a"/>
    <path d="M405 645 Q475 585 545 645 Z" fill="#64748b"/>
    <line x1="635" y1="490" x2="965" y2="490" stroke="#334155" stroke-width="7"/>
    <line x1="635" y1="530" x2="920" y2="530" stroke="#64748b" stroke-width="5"/>
    <line x1="635" y1="570" x2="870" y2="570" stroke="#64748b" stroke-width="5"/>
    <line x1="355" y1="720" x2="965" y2="720" stroke="#475569" stroke-width="5"/>
    <line x1="355" y1="765" x2="940" y2="765" stroke="#64748b" stroke-width="4.5"/>
    <line x1="355" y1="810" x2="890" y2="810" stroke="#64748b" stroke-width="4.5"/>
    <line x1="355" y1="855" x2="950" y2="855" stroke="#64748b" stroke-width="4.5"/>
    <line x1="355" y1="900" x2="810" y2="900" stroke="#64748b" stroke-width="4.5"/>
    <circle cx="885" cy="1030" r="68" fill="#b91c1c" stroke="#7f1d1d" stroke-width="5"/>
    <circle cx="885" cy="1030" r="50" fill="none" stroke="#fca5a5" stroke-width="3" stroke-dasharray="8 6"/>
    <g transform="translate(205, 995)">
      <circle cx="0" cy="0" r="92" fill="#e2e8f0" stroke="#94a3b8" stroke-width="10"/>
      <circle cx="0" cy="0" r="74" fill="#0f172a" stroke="#f59e0b" stroke-width="3"/>
      <polygon points="0,-58 14,0 0,14 -14,0" fill="#ef4444"/>
      <polygon points="0,58 14,0 0,-14 -14,0" fill="#f8fafc"/>
      <circle cx="0" cy="0" r="9" fill="#fbbf24"/>
    </g>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#nightSkyGrad)"/>
    <circle cx="860" cy="430" r="240" fill="url(#moonGlow)"/>
    <circle cx="860" cy="430" r="78" fill="#fef9c3"/>
    <g fill="#ffffff" opacity="0.75">
      <circle cx="170" cy="340" r="2.5"/><circle cx="310" cy="295" r="2"/><circle cx="520" cy="360" r="3"/>
      <circle cx="1040" cy="310" r="2.5"/><circle cx="240" cy="490" r="2"/><circle cx="650" cy="285" r="2.5"/>
    </g>
    ${drawWaves(910)}
    ${drawBrigantineShip(610, 905, 1.04)}
  </svg>`;
}

function buildReconNightSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#oceanGrad)"/>
    <circle cx="600" cy="740" r="640" fill="url(#amberLamp)"/>
    <g stroke="#7dd3fc" stroke-opacity="0.15" stroke-width="2">
      <line x1="0" y1="420" x2="1200" y2="420"/><line x1="0" y1="620" x2="1200" y2="620"/>
      <line x1="0" y1="820" x2="1200" y2="820"/><line x1="0" y1="1020" x2="1200" y2="1020"/>
      <line x1="300" y1="240" x2="300" y2="1220"/><line x1="600" y1="240" x2="600" y2="1220"/>
      <line x1="900" y1="240" x2="900" y2="1220"/>
    </g>
    <path d="M80 460 Q210 380 340 440 Q430 510 390 650 Q310 760 170 720 Q70 640 80 460 Z" fill="#2c5e4f" stroke="#86efac" stroke-width="3"/>
    <path d="M740 420 Q920 350 1080 450 Q1130 600 1020 770 Q860 820 750 690 Q700 550 740 420 Z" fill="#2c5e4f" stroke="#86efac" stroke-width="3"/>
    <circle cx="560" cy="890" r="42" fill="#2c5e4f" stroke="#86efac" stroke-width="2.5"/>
    <circle cx="635" cy="940" r="24" fill="#2c5e4f" stroke="#86efac" stroke-width="2.5"/>
    <path d="M295 565 C470 430, 660 660, 855 585" fill="none" stroke="#fbbf24" stroke-width="8" stroke-dasharray="18 10" stroke-linecap="round"/>
    <circle cx="295" cy="565" r="20" fill="#38bdf8" stroke="#ffffff" stroke-width="4"/>
    <circle cx="855" cy="585" r="24" fill="#ef4444" stroke="#ffffff" stroke-width="4"/>
    <g transform="translate(190, 965)">
      <circle cx="0" cy="0" r="78" fill="#0f2942" stroke="#fbbf24" stroke-width="4"/>
      <polygon points="0,-54 12,0 0,14 -12,0" fill="#ef4444"/>
      <polygon points="0,54 12,0 0,-14 -12,0" fill="#f8fafc"/>
      <circle cx="0" cy="0" r="8" fill="#fbbf24"/>
    </g>
  </svg>`;
}

function buildArchiveCorridorSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#nightSkyGrad)"/>
    <circle cx="600" cy="740" r="620" fill="url(#amberLamp)"/>
    <line x1="210" y1="360" x2="210" y2="1120" stroke="#fbbf24" stroke-width="7"/>
    <circle cx="210" cy="430" r="22" fill="#38bdf8" stroke="#ffffff" stroke-width="4"/>
    <rect x="265" y="375" width="730" height="115" rx="12" fill="url(#paperDoc)" stroke="#d97706" stroke-width="3"/>
    <line x1="305" y1="420" x2="620" y2="420" stroke="#1e293b" stroke-width="7"/>
    <line x1="305" y1="455" x2="930" y2="455" stroke="#64748b" stroke-width="4.5"/>
    <circle cx="210" cy="690" r="24" fill="#fbbf24" stroke="#ffffff" stroke-width="4"/>
    <rect x="265" y="635" width="730" height="115" rx="12" fill="url(#paperDoc)" stroke="#0284c7" stroke-width="3"/>
    <line x1="305" y1="680" x2="670" y2="680" stroke="#1e293b" stroke-width="7"/>
    <line x1="305" y1="715" x2="945" y2="715" stroke="#64748b" stroke-width="4.5"/>
    <circle cx="210" cy="950" r="22" fill="#ef4444" stroke="#ffffff" stroke-width="4"/>
    <rect x="265" y="895" width="730" height="115" rx="12" fill="url(#paperDoc)" stroke="#b91c1c" stroke-width="3"/>
    <line x1="305" y1="940" x2="640" y2="940" stroke="#1e293b" stroke-width="7"/>
    <line x1="305" y1="975" x2="910" y2="975" stroke="#64748b" stroke-width="4.5"/>
  </svg>`;
}

function buildEvidenceTableSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#deskLeather)"/>
    <circle cx="600" cy="760" r="650" fill="url(#amberLamp)"/>
    <rect x="85" y="340" width="485" height="790" rx="12" fill="url(#paperDoc)" stroke="#94a3b8" stroke-width="4" transform="rotate(-1.5 327 735)"/>
    <rect x="630" y="340" width="485" height="790" rx="12" fill="url(#paperDoc)" stroke="#d97706" stroke-width="4" transform="rotate(1.5 872 735)"/>
    <rect x="130" y="455" width="390" height="220" rx="8" fill="#cbd5e1" stroke="#475569" stroke-width="3"/>
    <line x1="130" y1="720" x2="495" y2="720" stroke="#334155" stroke-width="6"/>
    <line x1="130" y1="765" x2="470" y2="765" stroke="#64748b" stroke-width="4.5"/>
    <line x1="130" y1="810" x2="430" y2="810" stroke="#64748b" stroke-width="4.5"/>
    <line x1="130" y1="855" x2="480" y2="855" stroke="#64748b" stroke-width="4.5"/>
    <rect x="675" y="455" width="390" height="220" rx="8" fill="#fef3c7" stroke="#d97706" stroke-width="3"/>
    <circle cx="870" cy="565" r="58" fill="none" stroke="#dc2626" stroke-width="5"/>
    <line x1="675" y1="720" x2="1045" y2="720" stroke="#78350f" stroke-width="6"/>
    <line x1="675" y1="765" x2="1015" y2="765" stroke="#92400e" stroke-width="4.5"/>
    <line x1="675" y1="810" x2="980" y2="810" stroke="#92400e" stroke-width="4.5"/>
    <line x1="675" y1="855" x2="1030" y2="855" stroke="#92400e" stroke-width="4.5"/>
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
 * or generate/cache a detailed fallback SVG scene in cacheDir. Returns { name: filePath }.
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

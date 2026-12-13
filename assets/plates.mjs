// Path: assets/plates.mjs
/**
 * Realistic, text-populated Case-File, Maritime & Archive scene plates for The Redacted Files.
 * 1) Checks repo/assets/scenes/ for custom scene images (.png, .jpg, .jpeg, .webp)
 * 2) Falls back to detailed cached procedural SVG scenes in cache/plates/.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;

const CACHE_VERSION = 'v7-realistic-text-scenes';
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
      <stop offset="0%" stop-color="#fcf9f0"/>
      <stop offset="65%" stop-color="#f2e7cc"/>
      <stop offset="100%" stop-color="#e2d1a8"/>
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

    <!-- Back sheet -->
    <rect x="125" y="345" width="760" height="845" rx="10" fill="#e8dcc0" stroke="#a6936c" stroke-width="3" transform="rotate(-3 505 767)"/>
    <text x="180" y="425" fill="#5c4d33" font-family="monospace" font-size="20" font-weight="bold" transform="rotate(-3 505 767)">EXHIBIT A // LOGBOOK ENTRY</text>
    <text x="180" y="465" fill="#6e5d40" font-family="sans-serif" font-size="18" transform="rotate(-3 505 767)">Vessel heading steady at 042 deg. Weather clear, sea moderate.</text>
    <text x="180" y="498" fill="#6e5d40" font-family="sans-serif" font-size="18" transform="rotate(-3 505 767)">Final entry logged prior to unexplained course deviation.</text>

    <!-- Main front letter / dossier sheet -->
    <rect x="255" y="375" width="790" height="845" rx="10" fill="url(#paperDoc)" stroke="#b8a682" stroke-width="4" transform="rotate(2 650 797)"/>
    <g transform="rotate(2 650 797)">
      <text x="315" y="432" fill="#991b1b" font-family="monospace" font-size="22" font-weight="bold">OFFICIAL CORRESPONDENCE // ARCHIVE COPY</text>
      <text x="315" y="464" fill="#475569" font-family="monospace" font-size="17">REF: ARCH-1872-09   |   STATUS: REVIEWED</text>
      <line x1="315" y1="482" x2="985" y2="482" stroke="#94a3b8" stroke-width="2.5"/>

      <!-- Photo / sketch box on left -->
      <rect x="315" y="505" width="245" height="175" rx="6" fill="#1e293b" stroke="#475569" stroke-width="4"/>
      <circle cx="437" cy="572" r="30" fill="#fde68a"/>
      <path d="M377 662 Q437 608 497 662 Z" fill="#64748b"/>
      <text x="437" y="655" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="14">PLATE 04 // RECORD</text>

      <!-- Typed letter text beside photo -->
      <text x="585" y="532" fill="#0f172a" font-family="sans-serif" font-size="21" font-weight="bold">TO: Maritime & Archive Board</text>
      <text x="585" y="564" fill="#334155" font-family="sans-serif" font-size="19">SUBJECT: Missing Manifest &</text>
      <text x="585" y="590" fill="#334155" font-family="sans-serif" font-size="19">Unaccounted Crew Departure</text>
      <text x="585" y="626" fill="#475569" font-family="sans-serif" font-size="18">Cargo seals intact, chronometer</text>
      <text x="585" y="652" fill="#475569" font-family="sans-serif" font-size="18">damaged, lifeboat missing.</text>

      <!-- Main body letter paragraphs -->
      <text x="315" y="724" fill="#1e293b" font-family="sans-serif" font-size="20">1. No distress signal was received prior to visual sighting at sea.</text>
      <text x="315" y="758" fill="#1e293b" font-family="sans-serif" font-size="20">2. Provisions and fresh water remained sufficient for several months.</text>
      <text x="315" y="792" fill="#1e293b" font-family="sans-serif" font-size="20">3. Navigation instruments showed conflicting readings in the final hours.</text>
      <text x="315" y="826" fill="#1e293b" font-family="sans-serif" font-size="20">4. Several pages of the original ledger were torn or left blank.</text>
      <text x="315" y="860" fill="#1e293b" font-family="sans-serif" font-size="20">5. Further inquiry recommended before closing the public record.</text>

      <!-- Signature & Wax Seal -->
      <text x="315" y="948" fill="#334155" font-family="Georgia, serif" font-style="italic" font-size="24">Signed: Chief Investigator, Field Desk</text>
      <text x="315" y="982" fill="#64748b" font-family="monospace" font-size="17">VERIFIED AGAINST ORIGINAL MICROFILM</text>
    </g>

    <circle cx="885" cy="1030" r="68" fill="#b91c1c" stroke="#7f1d1d" stroke-width="5"/>
    <circle cx="885" cy="1030" r="50" fill="none" stroke="#fca5a5" stroke-width="3" stroke-dasharray="8 6"/>
    <text x="885" y="1025" text-anchor="middle" fill="#ffffff" font-family="monospace" font-size="16" font-weight="bold">ARCHIVE</text>
    <text x="885" y="1047" text-anchor="middle" fill="#fde68a" font-family="monospace" font-size="15" font-weight="bold">SEALED</text>

    <g transform="translate(205, 995)">
      <circle cx="0" cy="0" r="92" fill="#e2e8f0" stroke="#94a3b8" stroke-width="10"/>
      <circle cx="0" cy="0" r="74" fill="#0f172a" stroke="#f59e0b" stroke-width="3"/>
      <text x="0" y="-54" text-anchor="middle" fill="#fbbf24" font-family="monospace" font-size="16" font-weight="bold">N</text>
      <text x="0" y="64" text-anchor="middle" fill="#94a3b8" font-family="monospace" font-size="15" font-weight="bold">S</text>
      <polygon points="0,-44 13,0 0,12 -13,0" fill="#ef4444"/>
      <polygon points="0,44 13,0 0,-12 -13,0" fill="#f8fafc"/>
      <circle cx="0" cy="0" r="8" fill="#fbbf24"/>
    </g>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#nightSkyGrad)"/>
    <circle cx="860" cy="430" r="240" fill="url(#moonGlow)"/>
    <circle cx="860" cy="430" r="78" fill="#fef9c3"/>
    <text x="120" y="345" fill="#7dd3fc" font-family="monospace" font-size="22" font-weight="bold">ATLANTIC SECTOR // LAST KNOWN TRACK</text>
    <text x="120" y="376" fill="#fde68a" font-family="monospace" font-size="18">WEATHER: OVERCAST  |  VISIBILITY: LOW  |  STATUS: UNRESOLVED</text>
    <g fill="#ffffff" opacity="0.75">
      <circle cx="170" cy="420" r="2.5"/><circle cx="310" cy="395" r="2"/><circle cx="520" cy="435" r="3"/>
      <circle cx="1040" cy="330" r="2.5"/><circle cx="240" cy="510" r="2"/><circle cx="650" cy="320" r="2.5"/>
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
    <g stroke="#7dd3fc" stroke-opacity="0.16" stroke-width="2">
      <line x1="0" y1="420" x2="1200" y2="420"/><line x1="0" y1="620" x2="1200" y2="620"/>
      <line x1="0" y1="820" x2="1200" y2="820"/><line x1="0" y1="1020" x2="1200" y2="1020"/>
      <line x1="300" y1="240" x2="300" y2="1220"/><line x1="600" y1="240" x2="600" y2="1220"/>
      <line x1="900" y1="240" x2="900" y2="1220"/>
    </g>
    <path d="M80 460 Q210 380 340 440 Q430 510 390 650 Q310 760 170 720 Q70 640 80 460 Z" fill="#2c5e4f" stroke="#86efac" stroke-width="3"/>
    <text x="225" y="555" text-anchor="middle" fill="#ecfdf5" font-family="monospace" font-size="22" font-weight="bold">DEPARTURE PORT</text>
    <text x="225" y="582" text-anchor="middle" fill="#a7f3d0" font-family="monospace" font-size="16">INITIAL LOG</text>

    <path d="M740 420 Q920 350 1080 450 Q1130 600 1020 770 Q860 820 750 690 Q700 550 740 420 Z" fill="#2c5e4f" stroke="#86efac" stroke-width="3"/>
    <text x="905" y="575" text-anchor="middle" fill="#fef3c7" font-family="monospace" font-size="22" font-weight="bold">RECOVERY ZONE</text>
    <text x="905" y="602" text-anchor="middle" fill="#fde68a" font-family="monospace" font-size="16">DRIFT CORRIDOR</text>

    <circle cx="560" cy="890" r="42" fill="#2c5e4f" stroke="#86efac" stroke-width="2.5"/>
    <circle cx="635" cy="940" r="24" fill="#2c5e4f" stroke="#86efac" stroke-width="2.5"/>
    <path d="M295 565 C470 430, 660 660, 855 585" fill="none" stroke="#fbbf24" stroke-width="8" stroke-dasharray="18 10" stroke-linecap="round"/>
    <circle cx="295" cy="565" r="20" fill="#38bdf8" stroke="#ffffff" stroke-width="4"/>
    <circle cx="855" cy="585" r="24" fill="#ef4444" stroke="#ffffff" stroke-width="4"/>
    <g transform="translate(190, 965)">
      <circle cx="0" cy="0" r="78" fill="#0f2942" stroke="#fbbf24" stroke-width="4"/>
      <text x="0" y="-48" text-anchor="middle" fill="#fbbf24" font-family="monospace" font-size="15" font-weight="bold">N</text>
      <polygon points="0,-40 12,0 0,12 -12,0" fill="#ef4444"/>
      <polygon points="0,40 12,0 0,-12 -12,0" fill="#f8fafc"/>
      <circle cx="0" cy="0" r="7" fill="#fbbf24"/>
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
    <rect x="265" y="375" width="730" height="118" rx="12" fill="url(#paperDoc)" stroke="#d97706" stroke-width="3"/>
    <text x="295" y="415" fill="#0f172a" font-family="monospace" font-size="21" font-weight="bold">PHASE 01 // INITIAL DEPARTURE & VOYAGE</text>
    <text x="295" y="447" fill="#334155" font-family="sans-serif" font-size="19">Vessel sets sail with full provisions and clear orders.</text>
    <text x="295" y="474" fill="#475569" font-family="sans-serif" font-size="18">Routine progress logged in early dispatches.</text>

    <circle cx="210" cy="690" r="24" fill="#fbbf24" stroke="#ffffff" stroke-width="4"/>
    <rect x="265" y="635" width="730" height="118" rx="12" fill="url(#paperDoc)" stroke="#0284c7" stroke-width="3"/>
    <text x="295" y="675" fill="#0f172a" font-family="monospace" font-size="21" font-weight="bold">PHASE 02 // SILENCE & MISSING INTERVAL</text>
    <text x="295" y="707" fill="#334155" font-family="sans-serif" font-size="19">Expected schedule breaks without warning or signal.</text>
    <text x="295" y="734" fill="#475569" font-family="sans-serif" font-size="18">Final entries leave key questions unanswered.</text>

    <circle cx="210" cy="950" r="22" fill="#ef4444" stroke="#ffffff" stroke-width="4"/>
    <rect x="265" y="895" width="730" height="118" rx="12" fill="url(#paperDoc)" stroke="#b91c1c" stroke-width="3"/>
    <text x="295" y="935" fill="#991b1b" font-family="monospace" font-size="21" font-weight="bold">PHASE 03 // AFTERMATH & ARCHIVE REVIEW</text>
    <text x="295" y="967" fill="#334155" font-family="sans-serif" font-size="19">Official inquiry and later records reopen the case.</text>
    <text x="295" y="994" fill="#475569" font-family="sans-serif" font-size="18">Contradictions remain part of the historical record.</text>
  </svg>`;
}

function buildEvidenceTableSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#deskLeather)"/>
    <circle cx="600" cy="760" r="650" fill="url(#amberLamp)"/>

    <!-- Left sheet: Official Record -->
    <rect x="85" y="340" width="485" height="790" rx="12" fill="url(#paperDoc)" stroke="#94a3b8" stroke-width="4" transform="rotate(-1.5 327 735)"/>
    <g transform="rotate(-1.5 327 735)">
      <text x="120" y="395" fill="#1e3a8a" font-family="monospace" font-size="21" font-weight="bold">DOCUMENT A // PUBLIC ACCOUNT</text>
      <line x1="120" y1="414" x2="535" y2="414" stroke="#94a3b8" stroke-width="2.5"/>
      <rect x="120" y="435" width="415" height="190" rx="8" fill="#dbeafe" stroke="#60a5fa" stroke-width="2.5"/>
      <text x="327" y="520" text-anchor="middle" fill="#1e3a8a" font-family="monospace" font-size="20" font-weight="bold">INITIAL REPORT</text>
      <text x="327" y="552" text-anchor="middle" fill="#334155" font-family="sans-serif" font-size="18">Surface facts presented as routine</text>
      <text x="125" y="672" fill="#0f172a" font-family="sans-serif" font-size="19" font-weight="bold">Key Points in Early File:</text>
      <text x="125" y="710" fill="#334155" font-family="sans-serif" font-size="18">• Straightforward explanation offered</text>
      <text x="125" y="746" fill="#334155" font-family="sans-serif" font-size="18">• Limited witness records attached</text>
      <text x="125" y="782" fill="#334155" font-family="sans-serif" font-size="18">• Gaps treated as minor anomalies</text>
      <text x="125" y="818" fill="#334155" font-family="sans-serif" font-size="18">• Early summary closed without full audit</text>
    </g>

    <!-- Right sheet: Later Discovery -->
    <rect x="630" y="340" width="485" height="790" rx="12" fill="url(#paperDoc)" stroke="#d97706" stroke-width="4" transform="rotate(1.5 872 735)"/>
    <g transform="rotate(1.5 872 735)">
      <text x="665" y="395" fill="#991b1b" font-family="monospace" font-size="21" font-weight="bold">DOCUMENT B // LATER FINDINGS</text>
      <line x1="665" y1="414" x2="1080" y2="414" stroke="#d97706" stroke-width="2.5"/>
      <rect x="665" y="435" width="415" height="190" rx="8" fill="#fef3c7" stroke="#f59e0b" stroke-width="2.5"/>
      <circle cx="872" cy="530" r="52" fill="none" stroke="#dc2626" stroke-width="5"/>
      <text x="872" y="536" text-anchor="middle" fill="#991b1b" font-family="monospace" font-size="16" font-weight="bold">DISCREPANCY</text>
      <text x="670" y="672" fill="#78350f" font-family="sans-serif" font-size="19" font-weight="bold">What Later Records Revealed:</text>
      <text x="670" y="710" fill="#451a03" font-family="sans-serif" font-size="18">• Timeline shifts under close review</text>
      <text x="670" y="746" fill="#451a03" font-family="sans-serif" font-size="18">• Missing details raise new questions</text>
      <text x="670" y="782" fill="#451a03" font-family="sans-serif" font-size="18">• Physical clues point beyond initial claim</text>
      <text x="670" y="818" fill="#451a03" font-family="sans-serif" font-size="18">• Core mystery remains debated today</text>
    </g>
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
 * or generate/cache a realistic fallback SVG scene in cacheDir. Returns { name: filePath }.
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

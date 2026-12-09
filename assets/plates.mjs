/**
 * Procedural Dark-Anime Intelligence War-Room SVG scene plate generator & local cache.
 * Generates crisp ink-linework, desaturated slate/olive/navy cel-shaded plates with
 * dark-anime character art into cache/plates/ so rendering needs zero network calls.
 */

import fs from 'node:fs';
import path from 'node:path';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;
const CACHE_VERSION = 'v2-dark-anime';

function commonDefs() {
  return `
  <defs>
    <linearGradient id="skyNight" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#050911"/>
      <stop offset="55%" stop-color="#0c1726"/>
      <stop offset="100%" stop-color="#060b12"/>
    </linearGradient>
    <linearGradient id="wallOlive" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0d151e"/>
      <stop offset="55%" stop-color="#18252f"/>
      <stop offset="100%" stop-color="#080d13"/>
    </linearGradient>
    <radialGradient id="lampCone" cx="50%" cy="18%" r="65%">
      <stop offset="0%" stop-color="#facc15" stop-opacity="0.36"/>
      <stop offset="45%" stop-color="#d97706" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="radarGlow" cx="50%" cy="42%" r="52%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.30"/>
      <stop offset="55%" stop-color="#0f2942" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="crimsonPulse" cx="50%" cy="44%" r="50%">
      <stop offset="0%" stop-color="#dc2626" stop-opacity="0.32"/>
      <stop offset="65%" stop-color="#7f1d1d" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="coatShade" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#2c3a32"/>
      <stop offset="55%" stop-color="#151e26"/>
      <stop offset="100%" stop-color="#070b11"/>
    </linearGradient>
    <linearGradient id="skinAnime" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#e3bc9a"/>
      <stop offset="65%" stop-color="#c69874"/>
      <stop offset="100%" stop-color="#8d6246"/>
    </linearGradient>
    <linearGradient id="deskMetal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#232e3c"/>
      <stop offset="100%" stop-color="#090d14"/>
    </linearGradient>
  </defs>`;
}

function animeOperativeSvg({ cx = 600, cy = 1040, scale = 1.0, eyeColor = '#ef4444', rimColor = '#facc15', hairColor = '#080d16' }) {
  return `
  <g transform="translate(${cx}, ${cy}) scale(${scale})">
    <!-- Dramatic rim glow -->
    <circle cx="0" cy="-40" r="250" fill="${eyeColor}" opacity="0.12"/>
    <!-- Spiky dark-anime back hair -->
    <path d="M-118 -135 L-162 -205 L-95 -225 L-72 -290 L-12 -258 L38 -302 L82 -242 L152 -218 L122 -135 L138 -30 L-138 -30 Z"
          fill="${hairColor}" stroke="#030508" stroke-width="6" stroke-linejoin="round"/>
    <!-- Coat / tactical shoulders -->
    <path d="M-245 310 L-198 75 L-75 20 L75 20 L198 75 L245 310 Z"
          fill="url(#coatShade)" stroke="#030508" stroke-width="7" stroke-linejoin="round"/>
    <!-- Popped high collar & inner shirt -->
    <path d="M-95 16 L-124 -62 L-56 -22 L0 74 L56 -22 L124 -62 L95 16 L0 116 Z"
          fill="#111827" stroke="#030508" stroke-width="6" stroke-linejoin="round"/>
    <!-- Rim highlights on coat & collar -->
    <path d="M-198 75 L-75 20 M198 75 L75 20 M-118 -58 L-58 -22"
          fill="none" stroke="${rimColor}" stroke-width="3.5" stroke-opacity="0.72"/>
    <!-- Neck with cel shadow -->
    <polygon points="-36,-56 36,-56 44,18 -44,18" fill="url(#skinAnime)" stroke="#030508" stroke-width="5"/>
    <polygon points="-38,-54 38,-54 34,-24 -34,-24" fill="#05070b" opacity="0.35"/>
    <!-- Sharp V-jawline anime face -->
    <path d="M-84 -158 L84 -158 L76 -84 L32 -40 L0 -28 L-32 -40 L-76 -84 Z"
          fill="url(#skinAnime)" stroke="#030508" stroke-width="6" stroke-linejoin="round"/>
    <!-- Right-side shadow plane -->
    <path d="M24 -158 L84 -158 L76 -84 L32 -40 L12 -34 Z" fill="#090d16" opacity="0.24"/>
    <!-- Sharp eyebrows -->
    <path d="M-66 -124 L-16 -108 M66 -124 L16 -108"
          stroke="#05070b" stroke-width="7" stroke-linecap="round"/>
    <!-- Intense anime eyes -->
    <g>
      <polygon points="-64,-104 -20,-110 -24,-92 -58,-94" fill="#f8fafc" stroke="#05070b" stroke-width="2.5"/>
      <circle cx="-42" cy="-101" r="9.5" fill="${eyeColor}"/>
      <circle cx="-42" cy="-101" r="4" fill="#05070b"/>
      <circle cx="-45" cy="-104" r="2.5" fill="#ffffff"/>

      <polygon points="64,-104 20,-110 24,-92 58,-94" fill="#f8fafc" stroke="#05070b" stroke-width="2.5"/>
      <circle cx="42" cy="-101" r="9.5" fill="${eyeColor}"/>
      <circle cx="42" cy="-101" r="4" fill="#05070b"/>
      <circle cx="39" cy="-104" r="2.5" fill="#ffffff"/>
    </g>
    <!-- Nose & mouth -->
    <path d="M2 -102 L-4 -74 L6 -71" fill="none" stroke="#4a251d" stroke-width="3.5" stroke-linecap="round"/>
    <line x1="-18" y1="-52" x2="18" y2="-53" stroke="#4a251d" stroke-width="4" stroke-linecap="round"/>
    <!-- Sweeping anime bangs -->
    <path d="M-92 -158 L92 -158 L82 -108 L56 -138 L34 -98 L6 -136 L-22 -94 L-46 -136 L-76 -104 Z"
          fill="${hairColor}" stroke="#030508" stroke-width="5" stroke-linejoin="round"/>
    <path d="M-65 -148 L-25 -125 M15 -150 L55 -122" stroke="${rimColor}" stroke-width="2.5" stroke-opacity="0.5"/>
  </g>`;
}

function buildDossierDeskSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#wallOlive)"/>
    <rect x="100" y="210" width="1000" height="760" fill="#101822" stroke="#04060a" stroke-width="6"/>
    <rect x="140" y="250" width="220" height="265" fill="#1b2632" stroke="#05070b" stroke-width="4" transform="rotate(-3 250 382)"/>
    <rect x="440" y="265" width="250" height="295" fill="#232c28" stroke="#05070b" stroke-width="4" transform="rotate(2 565 412)"/>
    <rect x="760" y="245" width="220" height="270" fill="#1b2632" stroke="#05070b" stroke-width="4" transform="rotate(-2 870 380)"/>
    <path d="M250 330 L560 410 L870 340 L530 515" fill="none" stroke="#dc2626" stroke-width="3.5" stroke-opacity="0.75"/>
    <circle cx="250" cy="330" r="8" fill="#ef4444" stroke="#05070b" stroke-width="3"/>
    <circle cx="560" cy="410" r="8" fill="#ef4444" stroke="#05070b" stroke-width="3"/>
    <circle cx="870" cy="340" r="8" fill="#ef4444" stroke="#05070b" stroke-width="3"/>
    <polygon points="600,110 100,1720 1100,1720" fill="url(#lampCone)"/>
    ${animeOperativeSvg({ cx: 600, cy: 1080, scale: 1.32, eyeColor: '#ef4444', rimColor: '#facc15' })}
    <polygon points="0,1540 1200,1500 1200,2100 0,2100" fill="url(#deskMetal)" stroke="#030508" stroke-width="7"/>
    <polygon points="140,1640 530,1600 570,1800 110,1850" fill="#2e3529" stroke="#05070b" stroke-width="5"/>
    <polygon points="640,1620 1040,1580 1090,1810 610,1850" fill="#1e293b" stroke="#05070b" stroke-width="5"/>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#skyNight)"/>
    <rect x="90" y="210" width="1020" height="940" fill="#081320" stroke="#1e3a5f" stroke-width="6"/>
    <circle cx="600" cy="650" r="360" fill="url(#radarGlow)" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="3"/>
    <circle cx="600" cy="650" r="240" fill="none" stroke="#38bdf8" stroke-opacity="0.24" stroke-dasharray="10 10" stroke-width="2"/>
    <line x1="90" y1="650" x2="1110" y2="650" stroke="#38bdf8" stroke-opacity="0.2" stroke-width="2"/>
    <line x1="600" y1="210" x2="600" y2="1150" stroke="#38bdf8" stroke-opacity="0.2" stroke-width="2"/>
    ${animeOperativeSvg({ cx: 280, cy: 1140, scale: 0.92, eyeColor: '#38bdf8', rimColor: '#38bdf8', hairColor: '#0b1320' })}
    ${animeOperativeSvg({ cx: 920, cy: 1140, scale: 0.92, eyeColor: '#facc15', rimColor: '#facc15', hairColor: '#12101c' })}
    ${animeOperativeSvg({ cx: 600, cy: 1180, scale: 1.25, eyeColor: '#38bdf8', rimColor: '#38bdf8', hairColor: '#070c15' })}
    <polygon points="0,1640 1200,1640 1200,2100 0,2100" fill="#090e17" stroke="#030508" stroke-width="7"/>
    <line x1="0" y1="1655" x2="1200" y2="1655" stroke="#38bdf8" stroke-opacity="0.4" stroke-width="3"/>
  </svg>`;
}

function buildReconNightSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#skyNight)"/>
    <polygon points="180,1520 50,0 320,0" fill="#38bdf8" opacity="0.10"/>
    <polygon points="980,1520 790,0 1140,0" fill="#facc15" opacity="0.09"/>
    <path d="M0 1560 L0 1220 L140 1220 L140 1080 L280 1080 L280 1300 L420 1300 L420 1160 L560 1160 L560 1290 L760 1290 L760 1040 L930 1040 L930 1260 L1080 1260 L1080 1130 L1200 1130 L1200 1560 Z"
          fill="#09111d" stroke="#030508" stroke-width="5"/>
    ${animeOperativeSvg({ cx: 740, cy: 1220, scale: 1.38, eyeColor: '#facc15', rimColor: '#facc15', hairColor: '#070b11' })}
    <rect x="0" y="1560" width="1200" height="540" fill="#060910" stroke="#030508" stroke-width="6"/>
  </svg>`;
}

function buildArchiveCorridorSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="#060a12"/>
    <polygon points="0,0 440,560 440,1360 0,2100" fill="#101924" stroke="#030508" stroke-width="6"/>
    <polygon points="1200,0 760,560 760,1360 1200,2100" fill="#101924" stroke="#030508" stroke-width="6"/>
    <rect x="440" y="560" width="320" height="800" fill="#09101a" stroke="#030508" stroke-width="6"/>
    <circle cx="600" cy="940" r="160" fill="url(#crimsonPulse)"/>
    ${animeOperativeSvg({ cx: 600, cy: 1120, scale: 1.24, eyeColor: '#ef4444', rimColor: '#ef4444', hairColor: '#070a11' })}
    <polygon points="440,1360 760,1360 1200,2100 0,2100" fill="#080d16" stroke="#030508" stroke-width="5"/>
  </svg>`;
}

function buildEvidenceTableSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="#080d16"/>
    <rect x="80" y="240" width="1040" height="1560" fill="#131c28" stroke="#030508" stroke-width="8"/>
    <polygon points="600,80 40,1780 1160,1780" fill="url(#lampCone)" opacity="0.65"/>
    <rect x="140" y="340" width="410" height="540" fill="#1f2937" stroke="#05070b" stroke-width="5" transform="rotate(-4 345 610)"/>
    <rect x="630" y="380" width="420" height="560" fill="#252c28" stroke="#05070b" stroke-width="5" transform="rotate(3 840 660)"/>
    <circle cx="600" cy="960" r="260" fill="url(#crimsonPulse)"/>
    ${animeOperativeSvg({ cx: 600, cy: 1150, scale: 1.22, eyeColor: '#ef4444', rimColor: '#facc15', hairColor: '#080c14' })}
  </svg>`;
}

const PLATE_BUILDERS = {
  dossier_desk: buildDossierDeskSvg,
  war_room_brief: buildWarRoomBriefSvg,
  recon_night: buildReconNightSvg,
  archive_corridor: buildArchiveCorridorSvg,
  evidence_table: buildEvidenceTableSvg,
};

/**
 * Ensure all reusable Dark-Anime SVG plates are cached locally and return { name: filePath }.
 */
export function ensurePlatesCached(cacheDir) {
  fs.mkdirSync(cacheDir, { recursive: true });
  const versionFile = path.join(cacheDir, '.plate_version');
  const staleVersion = !fs.existsSync(versionFile) || fs.readFileSync(versionFile, 'utf-8').trim() !== CACHE_VERSION;

  const platePaths = {};
  for (const [name, builder] of Object.entries(PLATE_BUILDERS)) {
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

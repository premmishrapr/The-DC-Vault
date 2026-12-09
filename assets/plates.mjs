/**
 * Hybrid Dark-Anime plate resolver & SVG fallback generator for The Redacted Files.
 * 1) Checks repo/assets/scenes/ for custom dark-anime images (.png, .jpg, .jpeg, .webp)
 * 2) Falls back to cached procedural SVG plates in cache/plates/ if no custom image exists.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;

const CACHE_VERSION = 'v4-hybrid-anime';
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const CUSTOM_SCENES_DIR = path.resolve(__dirname, 'scenes');
const IMAGE_EXT_PRIORITY = ['.png', '.webp', '.jpg', '.jpeg'];

function commonDefs() {
  return `
  <defs>
    <linearGradient id="noirSky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#04070d"/>
      <stop offset="50%" stop-color="#0b1526"/>
      <stop offset="100%" stop-color="#05080f"/>
    </linearGradient>
    <linearGradient id="bunkerWall" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0c131d"/>
      <stop offset="55%" stop-color="#17222d"/>
      <stop offset="100%" stop-color="#070b11"/>
    </linearGradient>
    <radialGradient id="crimsonCore" cx="50%" cy="38%" r="55%">
      <stop offset="0%" stop-color="#ef4444" stop-opacity="0.42"/>
      <stop offset="50%" stop-color="#991b1b" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="amberSpotlight" cx="50%" cy="24%" r="60%">
      <stop offset="0%" stop-color="#facc15" stop-opacity="0.38"/>
      <stop offset="48%" stop-color="#ea580c" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="cyanGridGlow" cx="50%" cy="42%" r="55%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="#0369a1" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="trenchCoat" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#27343d"/>
      <stop offset="55%" stop-color="#111822"/>
      <stop offset="100%" stop-color="#06090f"/>
    </linearGradient>
    <linearGradient id="animeSkin" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#f0cba8"/>
      <stop offset="60%" stop-color="#cf9b72"/>
      <stop offset="100%" stop-color="#7c5036"/>
    </linearGradient>
    <linearGradient id="hairGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#182232"/>
      <stop offset="100%" stop-color="#05080e"/>
    </linearGradient>
  </defs>`;
}

function detailedAnimeHero({
  cx = 600,
  cy = 1040,
  scale = 1.35,
  eyeColor = '#ef4444',
  rimColor = '#facc15',
  accentSecondary = '#38bdf8',
}) {
  return `
  <g transform="translate(${cx}, ${cy}) scale(${scale})">
    <circle cx="0" cy="-50" r="320" fill="${eyeColor}" opacity="0.16"/>
    <circle cx="0" cy="-70" r="210" fill="${rimColor}" opacity="0.10"/>
    <g stroke="${rimColor}" stroke-opacity="0.24" stroke-width="2.5">
      <line x1="-260" y1="-260" x2="-95" y2="-65"/>
      <line x1="260" y1="-260" x2="95" y2="-65"/>
      <line x1="-290" y1="70" x2="-120" y2="30"/>
      <line x1="290" y1="70" x2="120" y2="30"/>
    </g>
    <path d="M-125 -130 L-185 -195 L-112 -222 L-92 -305 L-22 -265 L28 -320 L78 -252 L162 -232 L128 -142 L156 -45 L95 10 L-95 10 L-156 -45 Z"
          fill="url(#hairGrad)" stroke="#030508" stroke-width="7" stroke-linejoin="round"/>
    <path d="M-95 -215 L-45 -185 M25 -235 L75 -195 M-110 -150 L-65 -125"
          stroke="${accentSecondary}" stroke-width="3" stroke-opacity="0.45" stroke-linecap="round"/>
    <path d="M-275 340 L-215 80 L-82 18 L82 18 L215 80 L275 340 Z"
          fill="url(#trenchCoat)" stroke="#030508" stroke-width="8" stroke-linejoin="round"/>
    <path d="M-104 16 L-138 -68 L-60 -24 L0 82 L60 -24 L138 -68 L104 16 L0 128 Z"
          fill="#0f1724" stroke="#030508" stroke-width="7" stroke-linejoin="round"/>
    <polygon points="0,12 -18,48 0,185 18,48" fill="${eyeColor}" stroke="#030508" stroke-width="4"/>
    <path d="M-215 80 L-82 18 M215 80 L82 18 M-132 -62 L-62 -24 M132 -62 L62 -24"
          fill="none" stroke="${rimColor}" stroke-width="4.5" stroke-opacity="0.82"/>
    <polygon points="-38,-58 38,-58 48,18 -48,18" fill="url(#animeSkin)" stroke="#030508" stroke-width="6"/>
    <polygon points="-40,-56 40,-56 36,-20 -36,-20" fill="#04070c" opacity="0.42"/>
    <path d="M-88 -164 L88 -164 L78 -84 L32 -36 L0 -22 L-32 -36 L-78 -84 Z"
          fill="url(#animeSkin)" stroke="#030508" stroke-width="7" stroke-linejoin="round"/>
    <path d="M18 -164 L88 -164 L78 -84 L32 -36 L8 -28 Z" fill="#060911" opacity="0.32"/>
    <path d="M-70 -128 L-14 -108 M70 -128 L14 -108"
          stroke="#05070b" stroke-width="8" stroke-linecap="round"/>
    <g>
      <polygon points="-66,-104 -18,-112 -22,-90 -60,-92" fill="#f8fafc" stroke="#05070b" stroke-width="3"/>
      <circle cx="-42" cy="-101" r="10.5" fill="${eyeColor}"/>
      <circle cx="-42" cy="-101" r="4.2" fill="#05070b"/>
      <circle cx="-46" cy="-105" r="3" fill="#ffffff"/>
      <polygon points="66,-104 18,-112 22,-90 60,-92" fill="#f8fafc" stroke="#05070b" stroke-width="3"/>
      <circle cx="42" cy="-101" r="10.5" fill="${eyeColor}"/>
      <circle cx="42" cy="-101" r="4.2" fill="#05070b"/>
      <circle cx="38" cy="-105" r="3" fill="#ffffff"/>
    </g>
    <path d="M2 -102 L-5 -72 L7 -68" fill="none" stroke="#4a2218" stroke-width="4" stroke-linecap="round"/>
    <path d="M-20 -48 Q0 -54 20 -48" fill="none" stroke="#4a2218" stroke-width="4.2" stroke-linecap="round"/>
    <path d="M-96 -164 L96 -164 L86 -104 L58 -142 L34 -94 L6 -140 L-22 -88 L-48 -140 L-78 -98 Z"
          fill="url(#hairGrad)" stroke="#030508" stroke-width="6" stroke-linejoin="round"/>
    <path d="M-70 -152 L-24 -124 M18 -154 L62 -120" stroke="${rimColor}" stroke-width="3" stroke-opacity="0.65"/>
  </g>`;
}

function buildDossierDeskSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#bunkerWall)"/>
    <circle cx="600" cy="860" r="640" fill="url(#amberSpotlight)"/>
    <circle cx="600" cy="960" r="520" fill="url(#crimsonCore)"/>
    <rect x="90" y="220" width="1020" height="760" fill="#0c1420" stroke="#030508" stroke-width="7"/>
    <rect x="135" y="265" width="230" height="280" fill="#182330" stroke="#05070b" stroke-width="5" transform="rotate(-3 250 405)"/>
    <rect x="460" y="280" width="260" height="300" fill="#232b27" stroke="#05070b" stroke-width="5" transform="rotate(2 590 430)"/>
    <rect x="800" y="260" width="230" height="275" fill="#182330" stroke="#05070b" stroke-width="5" transform="rotate(-2 915 397)"/>
    <path d="M250 350 L590 430 L915 350 L560 540" fill="none" stroke="#ef4444" stroke-width="4" stroke-opacity="0.8"/>
    ${detailedAnimeHero({ cx: 600, cy: 1080, scale: 1.42, eyeColor: '#ef4444', rimColor: '#facc15', accentSecondary: '#38bdf8' })}
    <polygon points="0,1540 1200,1500 1200,2100 0,2100" fill="#090e17" stroke="#030508" stroke-width="8"/>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#noirSky)"/>
    <circle cx="600" cy="760" r="620" fill="url(#cyanGridGlow)"/>
    <circle cx="600" cy="920" r="540" fill="url(#crimsonCore)"/>
    <circle cx="600" cy="680" r="390" fill="none" stroke="#38bdf8" stroke-opacity="0.32" stroke-width="3"/>
    <circle cx="600" cy="680" r="250" fill="none" stroke="#ef4444" stroke-opacity="0.28" stroke-dasharray="12 10" stroke-width="2.5"/>
    ${detailedAnimeHero({ cx: 270, cy: 1150, scale: 0.96, eyeColor: '#38bdf8', rimColor: '#38bdf8', accentSecondary: '#facc15' })}
    ${detailedAnimeHero({ cx: 930, cy: 1150, scale: 0.96, eyeColor: '#facc15', rimColor: '#facc15', accentSecondary: '#ef4444' })}
    ${detailedAnimeHero({ cx: 600, cy: 1140, scale: 1.38, eyeColor: '#ef4444', rimColor: '#38bdf8', accentSecondary: '#facc15' })}
    <polygon points="0,1640 1200,1640 1200,2100 0,2100" fill="#070b13" stroke="#030508" stroke-width="8"/>
  </svg>`;
}

function buildReconNightSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#noirSky)"/>
    <polygon points="180,1520 30,0 340,0" fill="#38bdf8" opacity="0.14"/>
    <polygon points="980,1520 770,0 1170,0" fill="#facc15" opacity="0.13"/>
    <circle cx="720" cy="1080" r="540" fill="url(#crimsonCore)"/>
    <path d="M0 1560 L0 1210 L150 1210 L150 1060 L290 1060 L290 1290 L430 1290 L430 1140 L570 1140 L570 1280 L760 1280 L760 1020 L940 1020 L940 1250 L1080 1250 L1080 1110 L1200 1110 L1200 1560 Z"
          fill="#08101c" stroke="#030508" stroke-width="6"/>
    ${detailedAnimeHero({ cx: 700, cy: 1180, scale: 1.45, eyeColor: '#facc15', rimColor: '#ef4444', accentSecondary: '#38bdf8' })}
    <rect x="0" y="1560" width="1200" height="540" fill="#05080f" stroke="#030508" stroke-width="7"/>
  </svg>`;
}

function buildArchiveCorridorSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="#050911"/>
    <polygon points="0,0 440,560 440,1360 0,2100" fill="#0f1824" stroke="#030508" stroke-width="7"/>
    <polygon points="1200,0 760,560 760,1360 1200,2100" fill="#0f1824" stroke="#030508" stroke-width="7"/>
    <rect x="440" y="560" width="320" height="800" fill="#080f19" stroke="#030508" stroke-width="7"/>
    <circle cx="600" cy="940" r="460" fill="url(#crimsonCore)"/>
    ${detailedAnimeHero({ cx: 600, cy: 1120, scale: 1.38, eyeColor: '#ef4444', rimColor: '#ef4444', accentSecondary: '#facc15' })}
    <polygon points="440,1360 760,1360 1200,2100 0,2100" fill="#070c15" stroke="#030508" stroke-width="6"/>
  </svg>`;
}

function buildEvidenceTableSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="#070c15"/>
    <rect x="75" y="235" width="1050" height="1580" fill="#111a26" stroke="#030508" stroke-width="8"/>
    <circle cx="600" cy="960" r="520" fill="url(#amberSpotlight)"/>
    <circle cx="600" cy="1020" r="420" fill="url(#crimsonCore)"/>
    <rect x="135" y="340" width="415" height="540" fill="#1c2634" stroke="#05070b" stroke-width="5" transform="rotate(-4 342 610)"/>
    <rect x="640" y="380" width="420" height="560" fill="#252c28" stroke="#05070b" stroke-width="5" transform="rotate(3 850 660)"/>
    ${detailedAnimeHero({ cx: 600, cy: 1130, scale: 1.35, eyeColor: '#ef4444', rimColor: '#facc15', accentSecondary: '#38bdf8' })}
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
 * Resolve each plate to a custom dark-anime image in assets/scenes/ when available,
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

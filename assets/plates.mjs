/**
 * Procedural Dark-Anime Intelligence War-Room SVG scene plate generator & local cache.
 * Generates crisp ink-linework, desaturated slate/olive/navy cel-shaded plates once
 * into cache/plates/ so rendering requires zero external network calls.
 */

import fs from 'node:fs';
import path from 'node:path';

export const PLATE_WIDTH = 1200;
export const PLATE_HEIGHT = 2100;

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
      <stop offset="60%" stop-color="#17232c"/>
      <stop offset="100%" stop-color="#090e14"/>
    </linearGradient>
    <radialGradient id="lampCone" cx="50%" cy="18%" r="65%">
      <stop offset="0%" stop-color="#facc15" stop-opacity="0.34"/>
      <stop offset="40%" stop-color="#d97706" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="radarGlow" cx="50%" cy="42%" r="52%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.28"/>
      <stop offset="55%" stop-color="#0f2942" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="crimsonPulse" cx="50%" cy="44%" r="50%">
      <stop offset="0%" stop-color="#dc2626" stop-opacity="0.28"/>
      <stop offset="65%" stop-color="#7f1d1d" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#05070b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="coatShade" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#2c3a32"/>
      <stop offset="55%" stop-color="#172026"/>
      <stop offset="100%" stop-color="#090d14"/>
    </linearGradient>
    <linearGradient id="deskMetal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#222d3a"/>
      <stop offset="100%" stop-color="#0b1018"/>
    </linearGradient>
  </defs>`;
}

function buildDossierDeskSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#wallOlive)"/>
    <!-- Background corkboard & vertical steel beams -->
    <rect x="110" y="210" width="980" height="740" fill="#101822" stroke="#04060a" stroke-width="6"/>
    <rect x="150" y="250" width="210" height="260" fill="#1b2632" stroke="#05070b" stroke-width="4" transform="rotate(-3 255 380)"/>
    <rect x="430" y="270" width="240" height="290" fill="#232c28" stroke="#05070b" stroke-width="4" transform="rotate(2 550 415)"/>
    <rect x="750" y="245" width="220" height="270" fill="#1b2632" stroke="#05070b" stroke-width="4" transform="rotate(-2 860 380)"/>
    <!-- Red investigation strings -->
    <path d="M260 330 L540 410 L860 340 L520 510" fill="none" stroke="#dc2626" stroke-width="3" stroke-opacity="0.7"/>
    <circle cx="260" cy="330" r="8" fill="#ef4444" stroke="#05070b" stroke-width="3"/>
    <circle cx="540" cy="410" r="8" fill="#ef4444" stroke="#05070b" stroke-width="3"/>
    <circle cx="860" cy="340" r="8" fill="#ef4444" stroke="#05070b" stroke-width="3"/>
    <!-- Overhead volumetric lamp cone -->
    <polygon points="600,110 120,1680 1080,1680" fill="url(#lampCone)"/>
    <path d="M598 0 L602 0 L602 105 L598 105 Z" fill="#05070b"/>
    <path d="M510 140 L690 140 L655 98 L545 98 Z" fill="#1f2937" stroke="#05070b" stroke-width="5"/>
    <ellipse cx="600" cy="142" rx="68" ry="12" fill="#facc15" opacity="0.85"/>
    <!-- Dark-anime analyst figure silhouette (over-shoulder three-quarter ink style) -->
    <path d="M240 1620 C260 1290 360 1180 490 1140 L600 1120 L710 1140 C850 1180 940 1290 960 1620 Z" fill="url(#coatShade)" stroke="#030508" stroke-width="7"/>
    <!-- Trench coat collar & sharp ink folds -->
    <path d="M485 1135 L540 1280 L600 1220 L660 1280 L715 1135" fill="#111923" stroke="#030508" stroke-width="6"/>
    <path d="M380 1260 L430 1480 M820 1260 L770 1480 M540 1280 L555 1560" stroke="#030508" stroke-width="4" fill="none"/>
    <!-- Rim lighting along shoulders -->
    <path d="M310 1260 C370 1185 450 1152 505 1142" fill="none" stroke="#facc15" stroke-width="4" stroke-opacity="0.55"/>
    <path d="M890 1260 C830 1185 750 1152 695 1142" fill="none" stroke="#facc15" stroke-width="4" stroke-opacity="0.55"/>
    <!-- Anime head & tousled hair silhouette -->
    <path d="M520 980 C515 880 560 835 605 835 C655 835 690 885 680 980 C675 1045 645 1105 600 1110 C555 1105 525 1045 520 980 Z" fill="#121a24" stroke="#030508" stroke-width="6"/>
    <path d="M510 945 L492 910 L530 875 L555 828 L605 815 L665 832 L695 875 L712 925 L685 955" fill="#090e16" stroke="#030508" stroke-width="5"/>
    <!-- Desk foreground surface with dossiers & CRT glow -->
    <polygon points="0,1520 1200,1480 1200,2100 0,2100" fill="url(#deskMetal)" stroke="#030508" stroke-width="7"/>
    <polygon points="150,1620 530,1580 570,1780 120,1830" fill="#2e3529" stroke="#05070b" stroke-width="5"/>
    <polygon points="640,1600 1030,1560 1080,1790 610,1830" fill="#1e293b" stroke="#05070b" stroke-width="5"/>
    <rect x="690" y="1640" width="260" height="22" fill="#05070b" transform="rotate(-4 690 1640)"/>
    <rect x="695" y="1690" width="190" height="22" fill="#dc2626" opacity="0.7" transform="rotate(-4 695 1690)"/>
  </svg>`;
}

function buildWarRoomBriefSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#skyNight)"/>
    <!-- War-Room illuminated tactical screen backdrop -->
    <rect x="90" y="210" width="1020" height="920" fill="#081320" stroke="#1e3a5f" stroke-width="6"/>
    <circle cx="600" cy="650" r="360" fill="url(#radarGlow)" stroke="#38bdf8" stroke-opacity="0.3" stroke-width="3"/>
    <circle cx="600" cy="650" r="240" fill="none" stroke="#38bdf8" stroke-opacity="0.22" stroke-dasharray="10 10" stroke-width="2"/>
    <line x1="90" y1="650" x2="1110" y2="650" stroke="#38bdf8" stroke-opacity="0.18" stroke-width="2"/>
    <line x1="600" y1="210" x2="600" y2="1130" stroke="#38bdf8" stroke-opacity="0.18" stroke-width="2"/>
    <!-- Crimson bunker ceiling warning strips -->
    <rect x="140" y="120" width="340" height="16" fill="#dc2626" opacity="0.65"/>
    <rect x="720" y="120" width="340" height="16" fill="#dc2626" opacity="0.65"/>
    <!-- Background anime operators -->
    <path d="M160 1560 C180 1280 260 1200 340 1200 C420 1200 490 1280 510 1560 Z" fill="#101926" stroke="#030508" stroke-width="6"/>
    <circle cx="335" cy="1105" r="70" fill="#101926" stroke="#030508" stroke-width="5"/>
    <path d="M690 1560 C710 1280 790 1200 870 1200 C950 1200 1020 1280 1040 1560 Z" fill="#101926" stroke="#030508" stroke-width="6"/>
    <circle cx="865" cy="1105" r="70" fill="#101926" stroke="#030508" stroke-width="5"/>
    <!-- Center foreground commander anime silhouette with glowing glasses glint -->
    <path d="M350 1760 C380 1380 460 1265 600 1265 C740 1265 820 1380 850 1760 Z" fill="url(#coatShade)" stroke="#030508" stroke-width="8"/>
    <path d="M510 1265 L560 1440 L600 1370 L640 1440 L690 1265" fill="#0d141e" stroke="#030508" stroke-width="6"/>
    <path d="M525 1105 C525 1005 560 965 600 965 C640 965 675 1005 675 1105 C670 1185 635 1235 600 1240 C565 1235 530 1185 525 1105 Z" fill="#141e2b" stroke="#030508" stroke-width="7"/>
    <!-- Sharp anime hair & glowing cyan rim highlight -->
    <path d="M515 1070 L500 1015 L555 955 L610 945 L670 965 L700 1020 L680 1075" fill="#080d14" stroke="#030508" stroke-width="6"/>
    <rect x="546" y="1095" width="42" height="14" rx="2" fill="#38bdf8" opacity="0.88"/>
    <rect x="612" y="1095" width="42" height="14" rx="2" fill="#38bdf8" opacity="0.88"/>
    <!-- Command table foreground -->
    <polygon points="0,1620 1200,1620 1200,2100 0,2100" fill="#090e17" stroke="#030508" stroke-width="7"/>
    <line x1="0" y1="1635" x2="1200" y2="1635" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="3"/>
  </svg>`;
}

function buildReconNightSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="url(#skyNight)"/>
    <!-- Searchlights slicing misty sky -->
    <polygon points="180,1520 50,0 320,0" fill="#38bdf8" opacity="0.09"/>
    <polygon points="980,1520 790,0 1140,0" fill="#facc15" opacity="0.08"/>
    <!-- Distant brutalist city / naval base skyline -->
    <path d="M0 1560 L0 1220 L140 1220 L140 1080 L280 1080 L280 1300 L420 1300 L420 1160 L560 1160 L560 1290 L760 1290 L760 1040 L930 1040 L930 1260 L1080 1260 L1080 1130 L1200 1130 L1200 1560 Z" fill="#09111d" stroke="#030508" stroke-width="5"/>
    <!-- Lit skyscraper window clusters -->
    <rect x="175" y="1140" width="14" height="14" fill="#facc15" opacity="0.5"/>
    <rect x="815" y="1100" width="14" height="14" fill="#38bdf8" opacity="0.5"/>
    <rect x="850" y="1135" width="14" height="14" fill="#facc15" opacity="0.5"/>
    <!-- Foreground dark-anime trench coat operative -->
    <path d="M560 1880 L615 1300 L725 1245 L880 1290 L980 1480 L940 1880 Z" fill="url(#coatShade)" stroke="#030508" stroke-width="7"/>
    <!-- Billowing coat hem lines -->
    <path d="M615 1300 L540 1720 M725 1245 L710 1820 M880 1290 L910 1750" stroke="#030508" stroke-width="5" fill="none"/>
    <!-- High upturned collar & sharp anime profile -->
    <path d="M675 1260 L650 1160 L725 1170 L790 1150 L775 1260 Z" fill="#19242d" stroke="#030508" stroke-width="6"/>
    <path d="M685 1160 C675 1075 715 1030 760 1035 C805 1040 825 1090 805 1165 Z" fill="#0f1722" stroke="#030508" stroke-width="6"/>
    <path d="M665 1105 L638 1085 L685 1045 L735 1015 L795 1032 L828 1088 L795 1125" fill="#070b11" stroke="#030508" stroke-width="5"/>
    <!-- Crimson eye/radio glint -->
    <circle cx="695" cy="1102" r="5" fill="#ef4444"/>
    <!-- Rain / atmospheric diagonal ink streaks -->
    <g stroke="#38bdf8" stroke-opacity="0.16" stroke-width="2">
      <line x1="120" y1="200" x2="70" y2="390"/>
      <line x1="420" y1="340" x2="370" y2="530"/>
      <line x1="880" y1="180" x2="830" y2="370"/>
      <line x1="1040" y1="540" x2="990" y2="730"/>
      <line x1="250" y1="720" x2="200" y2="910"/>
    </g>
    <rect x="0" y="1560" width="1200" height="540" fill="#060910" stroke="#030508" stroke-width="6"/>
  </svg>`;
}

function buildArchiveCorridorSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="#060a12"/>
    <!-- Perspective corridor walls -->
    <polygon points="0,0 440,560 440,1360 0,2100" fill="#101924" stroke="#030508" stroke-width="6"/>
    <polygon points="1200,0 760,560 760,1360 1200,2100" fill="#101924" stroke="#030508" stroke-width="6"/>
    <!-- Filing cabinet bays left & right -->
    <line x1="150" y1="180" x2="150" y2="1840" stroke="#030508" stroke-width="6"/>
    <line x1="295" y1="370" x2="295" y2="1600" stroke="#030508" stroke-width="6"/>
    <line x1="1050" y1="180" x2="1050" y2="1840" stroke="#030508" stroke-width="6"/>
    <line x1="905" y1="370" x2="905" y2="1600" stroke="#030508" stroke-width="6"/>
    <!-- Vault end wall & glowing red clearance lock -->
    <rect x="440" y="560" width="320" height="800" fill="#09101a" stroke="#030508" stroke-width="6"/>
    <circle cx="600" cy="940" r="145" fill="url(#crimsonPulse)"/>
    <rect x="520" y="720" width="160" height="440" fill="#131c29" stroke="#030508" stroke-width="6"/>
    <circle cx="705" cy="950" r="10" fill="#ef4444"/>
    <!-- Overhead caged corridor lights -->
    <polygon points="600,220 260,1650 940,1650" fill="url(#lampCone)" opacity="0.72"/>
    <rect x="545" y="180" width="110" height="24" fill="#facc15" opacity="0.82" stroke="#030508" stroke-width="4"/>
    <!-- Floor perspective lines -->
    <polygon points="440,1360 760,1360 1200,2100 0,2100" fill="#080d16" stroke="#030508" stroke-width="5"/>
    <line x1="510" y1="1360" x2="310" y2="2100" stroke="#1e293b" stroke-width="3"/>
    <line x1="690" y1="1360" x2="890" y2="2100" stroke="#1e293b" stroke-width="3"/>
  </svg>`;
}

function buildEvidenceTableSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PLATE_WIDTH}" height="${PLATE_HEIGHT}" viewBox="0 0 ${PLATE_WIDTH} ${PLATE_HEIGHT}">
    ${commonDefs()}
    <rect width="1200" height="2100" fill="#080d16"/>
    <!-- Lit forensic table surface -->
    <rect x="80" y="240" width="1040" height="1560" fill="#131c28" stroke="#030508" stroke-width="8"/>
    <polygon points="600,80 40,1780 1160,1780" fill="url(#lampCone)" opacity="0.65"/>
    <!-- Microfilm & classified paper sheets -->
    <rect x="140" y="340" width="410" height="540" fill="#1f2937" stroke="#05070b" stroke-width="5" transform="rotate(-4 345 610)"/>
    <rect x="630" y="380" width="420" height="560" fill="#252c28" stroke="#05070b" stroke-width="5" transform="rotate(3 840 660)"/>
    <rect x="190" y="1020" width="820" height="580" fill="#16202e" stroke="#05070b" stroke-width="6"/>
    <!-- Redaction bars & connecting threat lines -->
    <rect x="200" y="470" width="260" height="26" fill="#05070b" transform="rotate(-4 200 470)"/>
    <rect x="200" y="530" width="210" height="26" fill="#05070b" transform="rotate(-4 200 530)"/>
    <rect x="690" y="500" width="290" height="28" fill="#dc2626" opacity="0.72" transform="rotate(3 690 500)"/>
    <circle cx="600" cy="960" r="240" fill="url(#crimsonPulse)"/>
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
  const platePaths = {};
  for (const [name, builder] of Object.entries(PLATE_BUILDERS)) {
    const outPath = path.join(cacheDir, `${name}.svg`);
    if (!fs.existsSync(outPath)) {
      fs.writeFileSync(outPath, builder(), 'utf-8');
    }
    platePaths[name] = outPath;
  }
  return platePaths;
}

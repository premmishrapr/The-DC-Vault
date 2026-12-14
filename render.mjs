#!/usr/bin/env node
// Path: render.mjs
/**
 * Fast 9:16 (1080x1920, 60 FPS) Multi-Scene compositor renderer for The Redacted Files.
 * Loads per-shot scene images from cache/episode_shots/shot_XX.jpg (with plate fallback)
 * and renders smooth pan/zoom + captions piped to FFmpeg.
 * Features: Zack D. Films-style 3D peel/cutaway layers, map/route overlays, narration-synced motion.
 */

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { fileURLToPath, pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer';
import { ensurePlatesCached } from './assets/plates.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const WIDTH = 1080;
const HEIGHT = 1920;
const FPS = 60;

function parseCliArgs(argv) {
  const defaultWorkers = Math.min(2, Math.max(1, Number(process.env.WORKERS || 2)));
  const opts = {
    script: path.resolve(__dirname, 'data/script.json'),
    lines: path.resolve(__dirname, 'data/lines.json'),
    audio: path.resolve(__dirname, 'audio/mix.m4a'),
    shotsDir: path.resolve(__dirname, 'cache/episode_shots'),
    out: path.resolve(__dirname, 'output/short.mp4'),
    thumb: path.resolve(__dirname, 'output/thumbnail.jpg'),
    maxSeconds: null,
    coverOnly: false,
    workers: defaultWorkers,
    previewDir: null,
  };

  for (let i = 2; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--script' && argv[i + 1]) opts.script = path.resolve(argv[++i]);
    else if (arg === '--lines' && argv[i + 1]) opts.lines = path.resolve(argv[++i]);
    else if (arg === '--audio' && argv[i + 1]) opts.audio = path.resolve(argv[++i]);
    else if (arg === '--shots-dir' && argv[i + 1]) opts.shotsDir = path.resolve(argv[++i]);
    else if (arg === '--out' && argv[i + 1]) opts.out = path.resolve(argv[++i]);
    else if (arg === '--thumb' && argv[i + 1]) opts.thumb = path.resolve(argv[++i]);
    else if (arg === '--max-seconds' && argv[i + 1]) opts.maxSeconds = Number(argv[++i]);
    else if (arg === '--workers' && argv[i + 1]) opts.workers = Math.min(4, Math.max(1, Number(argv[++i])));
    else if (arg === '--preview-dir' && argv[i + 1]) opts.previewDir = path.resolve(argv[++i]);
    else if (arg === '--fps' && argv[i + 1]) {
      const requestedFps = Number(argv[++i]);
      if (requestedFps !== FPS) {
        throw new Error(`Output frame rate is locked to ${FPS} fps (got ${requestedFps})`);
      }
    }
    else if (arg === '--cover-only') opts.coverOnly = true;
  }
  return opts;
}

function resolveChromeExecutable() {
  const candidates = [
    process.env.CHROME_PATH,
    process.env.PUPPETEER_EXECUTABLE_PATH,
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
  ].filter(Boolean);

  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  return undefined;
}

async function launchPersistentBrowser(executablePath) {
  const baseArgs = [
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--disable-dev-shm-usage',
    '--disable-gpu',
    '--headless=new',
    `--window-size=${WIDTH},${HEIGHT}`,
  ];

  try {
    return await puppeteer.launch({
      headless: 'new',
      executablePath,
      defaultViewport: { width: WIDTH, height: HEIGHT, deviceScaleFactor: 1 },
      args: baseArgs,
    });
  } catch (err) {
    if (process.env.DISPLAY) {
      console.warn(`[render] --headless=new launch failed (${err.message}); falling back to Xvfb ${process.env.DISPLAY}...`);
      const xvfbArgs = baseArgs.filter((a) => a !== '--headless=new');
      return await puppeteer.launch({
        headless: false,
        executablePath,
        defaultViewport: { width: WIDTH, height: HEIGHT, deviceScaleFactor: 1 },
        args: xvfbArgs,
      });
    }
    throw err;
  }
}

function mimeTypeForImage(filePath) {
  const ext = path.extname(filePath).toLowerCase();
  if (ext === '.png') return 'image/png';
  if (ext === '.webp') return 'image/webp';
  if (ext === '.jpg' || ext === '.jpeg') return 'image/jpeg';
  return 'image/svg+xml';
}

function fileToDataUrl(filePath) {
  const buf = fs.readFileSync(filePath);
  const mime = mimeTypeForImage(filePath);
  return `data:${mime};base64,${buf.toString('base64')}`;
}

function loadPlateDataUrls() {
  const platePaths = ensurePlatesCached(path.resolve(__dirname, 'cache/plates'));
  const result = {};
  for (const [name, filePath] of Object.entries(platePaths)) {
    result[name] = fileToDataUrl(filePath);
    console.log(`[render] Loaded fallback plate '${name}' <- ${path.relative(__dirname, filePath)}`);
  }
  return result;
}

function loadShotDataUrls(shotsDir, expectedCount) {
  const shotUrls = [];
  if (!shotsDir || !fs.existsSync(shotsDir)) return shotUrls;

  const files = fs
    .readdirSync(shotsDir)
    .filter((f) => /^shot_\d+\.(jpe?g|png|webp)$/i.test(f))
    .sort();

  for (const fname of files) {
    const full = path.join(shotsDir, fname);
    shotUrls.push(fileToDataUrl(full));
  }
  if (shotUrls.length > 0) {
    console.log(`[render] Loaded ${shotUrls.length} generated shot scene(s) from ${path.relative(__dirname, shotsDir)} (expected=${expectedCount})`);
  }
  return shotUrls;
}

async function writeFrame(stream, buf) {
  if (!stream.write(buf)) {
    await once(stream, 'drain');
  }
}

async function runFfmpeg(args, label) {
  const proc = spawn('ffmpeg', args, { stdio: ['ignore', 'ignore', 'pipe'] });
  let errLog = '';
  proc.stderr.on('data', (chunk) => {
    errLog += chunk.toString();
    if (errLog.length > 8000) errLog = errLog.slice(-8000);
  });
  const [code] = await once(proc, 'close');
  if (code !== 0) {
    throw new Error(`${label} failed (exit ${code}):\n${errLog}`);
  }
}

async function renderShardWorker({
  browser,
  compositorUrl,
  plateDataUrls,
  shotDataUrls,
  scriptData,
  linesData,
  workerId,
  startFrame,
  endFrame,
  shardPath,
  totalFrames,
  startMs,
}) {
  const page = await browser.newPage();
  try {
    await page.setViewport({ width: WIDTH, height: HEIGHT, deviceScaleFactor: 1 });
    await page.goto(compositorUrl, { waitUntil: 'load' });
    await page.evaluate(
      (payload) => window.initCompositor(payload),
      { plateDataUrls, shotDataUrls, script: scriptData, lines: linesData }
    );

    const ff = spawn(
      'ffmpeg',
      [
        '-y',
        '-f', 'image2pipe',
        '-vcodec', 'mjpeg',
        '-framerate', String(FPS),
        '-i', 'pipe:0',
        '-c:v', 'libx264',
        '-preset', 'veryfast',
        '-crf', '21',
        '-maxrate', '6M',
        '-bufsize', '12M',
        '-pix_fmt', 'yuv420p',
        '-g', String(FPS),
        '-keyint_min', String(FPS),
        '-sc_threshold', '0',
        '-r', String(FPS),
        shardPath,
      ],
      { stdio: ['pipe', 'ignore', 'pipe'] }
    );

    let ffErr = '';
    ff.stderr.on('data', (chunk) => {
      ffErr += chunk.toString();
      if (ffErr.length > 8000) ffErr = ffErr.slice(-8000);
    });

    const shardCount = endFrame - startFrame;
    for (let frameIdx = startFrame; frameIdx < endFrame; frameIdx += 1) {
      const tSec = frameIdx / FPS;
      const b64 = await page.evaluate(
        (t, f) => window.renderFrameToJpeg(t, f),
        tSec,
        frameIdx
      );
      await writeFrame(ff.stdin, Buffer.from(b64, 'base64'));

      const done = frameIdx - startFrame + 1;
      if (done % (FPS * 5) === 0 || frameIdx === endFrame - 1) {
        const elapsed = ((Date.now() - startMs) / 1000).toFixed(1);
        console.log(
          `[render][worker-${workerId}] ${done}/${shardCount} frames (total=${totalFrames}, ${elapsed}s elapsed)`
        );
      }
    }

    ff.stdin.end();
    const [code] = await once(ff, 'close');
    if (code !== 0) {
      throw new Error(`Worker ${workerId} FFmpeg failed (exit ${code}):\n${ffErr}`);
    }
  } finally {
    await page.close();
  }
}

async function verifyAudioIsAudible(audioPath) {
  const stats = fs.statSync(audioPath);
  if (stats.size < 1024) {
    throw new Error(`Audio file is empty or too small: ${audioPath}`);
  }
  const proc = spawn('ffmpeg', ['-v', 'info', '-i', audioPath, '-af', 'volumedetect', '-f', 'null', '-'], {
    stdio: ['ignore', 'ignore', 'pipe'],
  });
  let log = '';
  proc.stderr.on('data', (c) => { log += c.toString(); });
  const [code] = await once(proc, 'close');
  if (code !== 0) {
    throw new Error(`Audio check failed on ${audioPath} (exit ${code}):\n${log}`);
  }
  const maxMatch = log.match(/max_volume:\s*([-\d.]+)\s*dB/);
  const meanMatch = log.match(/mean_volume:\s*([-\d.]+)\s*dB/);
  const maxDb = maxMatch ? Number(maxMatch[1]) : -100;
  const meanDb = meanMatch ? Number(meanMatch[1]) : -100;
  console.log(`[render] Verified audio (${path.basename(audioPath)}): mean=${meanDb} dB, max=${maxDb} dB`);
  if (maxDb < -30 || meanDb < -45) {
    throw new Error(`Refusing to mux silent audio (${audioPath}: mean=${meanDb} dB, max=${maxDb} dB)`);
  }
}

async function main() {
  const opts = parseCliArgs(process.argv);

  if (!fs.existsSync(opts.script)) throw new Error(`Script JSON not found: ${opts.script}`);
  if (!fs.existsSync(opts.lines)) throw new Error(`Lines JSON not found: ${opts.lines}`);
  if (!opts.coverOnly && !fs.existsSync(opts.audio)) {
    throw new Error(`Mixed audio not found: ${opts.audio}`);
  }
  if (!opts.coverOnly) {
    await verifyAudioIsAudible(opts.audio);
  }

  const scriptData = JSON.parse(fs.readFileSync(opts.script, 'utf-8'));
  const linesData = JSON.parse(fs.readFileSync(opts.lines, 'utf-8'));
  if (linesData.synthetic && String(process.env.DRY_RUN || '').toLowerCase() === 'false') {
    throw new Error('Refusing to render synthetic fallback audio in live mode (DRY_RUN=false).');
  }
  const expectedShots = Math.max(
    (linesData.lines || []).length,
    (scriptData.shots || []).length,
    1
  );
  const plateDataUrls = loadPlateDataUrls();
  const shotDataUrls = loadShotDataUrls(opts.shotsDir, expectedShots);
  const compositorUrl = pathToFileURL(path.resolve(__dirname, 'compositor.html')).href;

  fs.mkdirSync(path.dirname(opts.out), { recursive: true });
  fs.mkdirSync(path.dirname(opts.thumb), { recursive: true });

  const executablePath = resolveChromeExecutable();
  console.log(`[render] Launching persistent Chromium (${executablePath || 'puppeteer-default'})...`);

  const browser = await launchPersistentBrowser(executablePath);
  const startMs = Date.now();

  try {
    const coverPage = await browser.newPage();
    try {
      await coverPage.setViewport({ width: WIDTH, height: HEIGHT, deviceScaleFactor: 1 });
      await coverPage.goto(compositorUrl, { waitUntil: 'load' });
      await coverPage.evaluate(
        (payload) => window.initCompositor(payload),
        { plateDataUrls, shotDataUrls, script: scriptData, lines: linesData }
      );

      const coverB64 = await coverPage.evaluate((s) => window.renderCoverToJpeg(s), scriptData);
      fs.writeFileSync(opts.thumb, Buffer.from(coverB64, 'base64'));
      console.log(
        `[render] Saved cover thumbnail: ${opts.thumb} (${Math.round(fs.statSync(opts.thumb).size / 1024)} KB)`
      );
    } finally {
      await coverPage.close();
    }

    if (opts.coverOnly) return;

    const rawDur = Number(linesData.total_duration) || 28;
    const renderDur = opts.maxSeconds ? Math.min(rawDur, opts.maxSeconds) : rawDur;
    const totalFrames = Math.max(1, Math.ceil(renderDur * FPS));
    const workerCount = totalFrames >= FPS * 2 ? Math.min(opts.workers, Math.floor(totalFrames / FPS)) : 1;

    console.log(
      `[render] Rendering ${totalFrames} frames (${renderDur.toFixed(2)}s @ ${FPS} FPS, ${WIDTH}x${HEIGHT}) across ${workerCount} page worker(s)...`
    );

    const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'rac-shards-'));
    try {
      const shards = [];
      const baseChunk = Math.floor(totalFrames / workerCount);
      let cursor = 0;
      for (let w = 0; w < workerCount; w += 1) {
        const count = w === workerCount - 1 ? totalFrames - cursor : baseChunk;
        shards.push({
          workerId: w,
          startFrame: cursor,
          endFrame: cursor + count,
          shardPath: path.join(tmpDir, `shard_${w}.mp4`),
        });
        cursor += count;
      }

      await Promise.all(
        shards.map((s) =>
          renderShardWorker({
            ...s,
            browser,
            compositorUrl,
            plateDataUrls,
            shotDataUrls,
            scriptData,
            linesData,
            totalFrames,
            startMs,
          })
        )
      );

      const concatTxt = path.join(tmpDir, 'concat.txt');
      fs.writeFileSync(
        concatTxt,
        shards.map((s) => `file '${s.shardPath.replace(/'/g, "'\\''")}'`).join('\n'),
        'utf-8'
      );

      await runFfmpeg(
        [
          '-y',
          '-f', 'concat',
          '-safe', '0',
          '-i', concatTxt,
          '-i', opts.audio,
          '-map', '0:v:0',
          '-map', '1:a:0',
          '-c:v', 'copy',
          '-c:a', 'aac',
          '-b:a', '192k',
          '-shortest',
          '-movflags', '+faststart',
          opts.out,
        ],
        'FFmpeg shard concat & audio mux'
      );

      const elapsedSec = ((Date.now() - startMs) / 1000).toFixed(1);
      const sizeMb = (fs.statSync(opts.out).size / (1024 * 1024)).toFixed(2);
      console.log(`[render] Completed MP4 in ${elapsedSec}s: ${opts.out} (${sizeMb} MB)`);
    } finally {
      fs.rmSync(tmpDir, { recursive: true, force: true });
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('[render] FATAL:', err);
  process.exit(1);
});

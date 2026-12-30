import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";
import { parse as parseToml } from "smol-toml";

export function findWebsiteDir() {
  const candidates = [
    process.cwd(),
    path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../.."),
  ];
  for (const start of candidates) {
    let dir = path.resolve(start);
    for (let depth = 0; depth < 6; depth += 1) {
      if (fs.existsSync(path.join(dir, "astro.config.mjs"))) {
        return dir;
      }
      const parent = path.dirname(dir);
      if (parent === dir) break;
      dir = parent;
    }
  }
  return process.cwd();
}

const WEBSITE_DIR = findWebsiteDir();
const EVALS_DIR = path.resolve(WEBSITE_DIR, "../evaluations");
const CACHE_DIR = path.join(WEBSITE_DIR, ".astro", "evals-cache");

/** @param {string} relPath */
export function slugifyAsset(relPath) {
  return relPath
    .replace(/^assets\//, "")
    .replace(/\.[^.]+$/, "")
    .replace(/[^a-zA-Z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .toLowerCase();
}

/**
 * Resolve all evaluation image and vector assets served under `evals-data/`.
 * Keeps outputs sourced directly from `evaluations/` without duplicating binaries in `website/public/`.
 */
export function collectEvalAssetMap() {
  /** @type {Map<string, { kind: "card-webp" | "full-webp" | "svg"; source: string }>} */
  const assets = new Map();

  const tasksDir = path.join(EVALS_DIR, "tasks");
  if (fs.existsSync(tasksDir)) {
    for (const entry of fs.readdirSync(tasksDir).sort()) {
      if (!entry.endsWith(".toml")) continue;
      const raw = fs.readFileSync(path.join(tasksDir, entry), "utf-8");
      const parsed = /** @type {Record<string, any>} */ (parseToml(raw));
      const refs = new Set();
      for (const call of parsed.calls ?? []) {
        for (const ref of call.references ?? []) {
          refs.add(ref);
        }
      }
      for (const ref of refs) {
        const src = path.join(tasksDir, ref);
        if (fs.existsSync(src) && /\.(png|jpe?g|webp)$/i.test(src)) {
          assets.set(`tasks/ref-${slugifyAsset(ref)}.webp`, {
            kind: "full-webp",
            source: src,
          });
        }
      }
      for (const seed of parsed.seeds ?? []) {
        const src = path.join(tasksDir, seed);
        if (fs.existsSync(src) && /\.(png|jpe?g|webp)$/i.test(src)) {
          assets.set(`tasks/seed-${slugifyAsset(seed)}.webp`, {
            kind: "full-webp",
            source: src,
          });
          assets.set(`tasks/seed-${slugifyAsset(seed)}-card.webp`, {
            kind: "card-webp",
            source: src,
          });
        }
      }
    }
  }

  const resultsDir = path.join(EVALS_DIR, "results");
  if (fs.existsSync(resultsDir)) {
    for (const taskId of fs.readdirSync(resultsDir).sort()) {
      const taskDir = path.join(resultsDir, taskId);
      if (!fs.statSync(taskDir).isDirectory()) continue;

      for (const runSlug of fs.readdirSync(taskDir).sort()) {
        if (runSlug.startsWith(".")) continue;
        const runDir = path.join(taskDir, runSlug);
        if (!fs.statSync(runDir).isDirectory()) continue;
        const resultFile = path.join(runDir, "result.json");
        if (!fs.existsSync(resultFile)) continue;

        const report = /** @type {Record<string, any>} */ (
          JSON.parse(fs.readFileSync(resultFile, "utf-8"))
        );
        const calls = Array.isArray(report.calls) ? report.calls : [];
        if (calls.length === 0) continue;

        const lastCall = calls[calls.length - 1];
        const finalRasterRel = lastCall.preview || lastCall.image;
        if (finalRasterRel) {
          const finalRasterPath = path.join(runDir, finalRasterRel);
          if (fs.existsSync(finalRasterPath) && /\.(png|jpe?g|webp)$/i.test(finalRasterPath)) {
            assets.set(`${taskId}/${runSlug}/card.webp`, {
              kind: "card-webp",
              source: finalRasterPath,
            });
            assets.set(`${taskId}/${runSlug}/final.webp`, {
              kind: "full-webp",
              source: finalRasterPath,
            });
          }
        }

        if (report.method === "svg" && lastCall.image && String(lastCall.image).endsWith(".svg")) {
          const svgPath = path.join(runDir, lastCall.image);
          if (fs.existsSync(svgPath)) {
            assets.set(`${taskId}/${runSlug}/final.svg`, {
              kind: "svg",
              source: svgPath,
            });
          }
        }

        if (calls.length > 1) {
          const firstCall = calls[0];
          const firstRasterRel = firstCall.preview || firstCall.image;
          if (firstRasterRel) {
            const firstRasterPath = path.join(runDir, firstRasterRel);
            if (fs.existsSync(firstRasterPath) && /\.(png|jpe?g|webp)$/i.test(firstRasterPath)) {
              assets.set(`${taskId}/${runSlug}/step-1-card.webp`, {
                kind: "card-webp",
                source: firstRasterPath,
              });
              assets.set(`${taskId}/${runSlug}/step-1.webp`, {
                kind: "full-webp",
                source: firstRasterPath,
              });
            }
          }
        }
      }
    }
  }

  return assets;
}

/**
 * Produce bytes for an evaluation asset, caching sharp WebP transcodes in `.astro/evals-cache/`.
 * @param {string} key
 * @param {{ kind: "card-webp" | "full-webp" | "svg"; source: string }} entry
 */
async function buildAssetBuffer(key, entry) {
  if (entry.kind === "svg") {
    return fs.readFileSync(entry.source);
  }
  const stat = fs.statSync(entry.source);
  const cacheName = `${key.replace(/[^a-zA-Z0-9._-]+/g, "__")}__${Math.round(stat.mtimeMs)}_${stat.size}_e6.webp`;
  const cacheFile = path.join(CACHE_DIR, cacheName);
  if (fs.existsSync(cacheFile)) {
    return fs.readFileSync(cacheFile);
  }
  fs.mkdirSync(CACHE_DIR, { recursive: true });
  const maxDim = entry.kind === "card-webp" ? 760 : 1400;
  const quality = entry.kind === "card-webp" ? 86 : 91;
  const buffer = await sharp(entry.source)
    .resize({ width: maxDim, height: maxDim, fit: "inside", withoutEnlargement: true })
    .webp({ quality, alphaQuality: 100, effort: 6 })
    .toBuffer();
  fs.writeFileSync(cacheFile, buffer);
  return buffer;
}

/** @returns {import("astro").AstroIntegration} */
export function evalsAssetsIntegration() {
  return {
    name: "evals-assets",
    hooks: {
      "astro:server:setup": ({ server }) => {
        // Without the site's base, which Astro strips before this middleware sees the path.
        const prefix = "/evals-data/";
        server.middlewares.use(async (req, res, next) => {
          const rawUrl = (req.url ?? "").split("?")[0];
          if (!rawUrl.startsWith(prefix)) {
            next();
            return;
          }
          const key = decodeURIComponent(rawUrl.slice(prefix.length));
          const map = collectEvalAssetMap();
          const entry = map.get(key);
          if (!entry) {
            next();
            return;
          }
          try {
            const buffer = await buildAssetBuffer(key, entry);
            res.statusCode = 200;
            res.setHeader(
              "Content-Type",
              entry.kind === "svg" ? "image/svg+xml; charset=utf-8" : "image/webp",
            );
            res.setHeader("Cache-Control", "public, max-age=3600");
            res.end(buffer);
          } catch (error) {
            next(error);
          }
        });
      },
      "astro:build:done": async ({ dir }) => {
        const outRoot = path.join(fileURLToPath(dir), "evals-data");
        const map = collectEvalAssetMap();
        for (const [key, entry] of map.entries()) {
          const target = path.join(outRoot, key);
          fs.mkdirSync(path.dirname(target), { recursive: true });
          fs.writeFileSync(target, await buildAssetBuffer(key, entry));
        }
      },
    },
  };
}

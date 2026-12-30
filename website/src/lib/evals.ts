import fs from "node:fs";
import path from "node:path";
import { parse as parseToml } from "smol-toml";
import { COPY } from "../copy";
import { withBase } from "./site";
import { findWebsiteDir, slugifyAsset } from "./evals-assets.mjs";

export type EvalMethod = "openai" | "elevenlabs" | "chatgpt" | "svg";
export type EvalStepMode = "create" | "draw" | "edit";

export interface EvalPromptBlock {
  type: "paragraph" | "list";
  text?: string;
  items?: string[];
}

export interface EvalTaskStep {
  index: number;
  mode: EvalStepMode;
  label: string;
  prompt: string;
  blocks: EvalPromptBlock[];
  references: string[];
}

export interface EvalTaskMedia {
  kind: "reference" | "seed";
  label: string;
  imageUrl: string | null;
  cardUrl: string | null;
}

export interface EvalRun {
  slug: string;
  taskId: string;
  method: EvalMethod;
  methodLabel: string;
  model: string | null;
  label: string;
  agentProvider: string | null;
  agentModel: string | null;
  agentLabel: string | null;
  reasoningEffort: string | null;
  transparent: boolean;
  toolVersion: string;
  finished: string;
  width: number;
  height: number;
  totalSeconds: number;
  callCount: number;
  generationCount: number;
  inputTokens: number | null;
  outputTokens: number | null;
  imageCost: number | null;
  imageCredits: number | null;
  agentCost: number | null;
  svgShapes: number | null;
  svgBytes: number | null;
  cardUrl: string;
  finalUrl: string;
  svgUrl: string | null;
  beforeCardUrl: string | null;
  beforeFullUrl: string | null;
  beforeLabel: string | null;
  finalLabel: string;
}

export interface EvalTask {
  id: string;
  number: string;
  title: string;
  name: string;
  transparent: boolean;
  svgCanvas: [number, number] | null;
  aspectRatio: string;
  media: EvalTaskMedia[];
  steps: EvalTaskStep[];
  runs: EvalRun[];
}

export interface ModelCatalogItem {
  slug: string;
  method: EvalMethod;
  methodLabel: string;
  label: string;
  detail: string;
  isDefault: boolean;
}

export interface ModelCatalogGroup {
  method: EvalMethod;
  label: string;
  items: ModelCatalogItem[];
}

const METHOD_LABELS: Record<EvalMethod, string> = COPY.evalsPage.methods;

const METHOD_ORDER: Record<EvalMethod, number> = {
  openai: 1,
  elevenlabs: 2,
  chatgpt: 3,
  svg: 4,
};

const MODEL_ORDER: Record<string, number> = {
  "gpt-image-2.6-sunburst": 1,
  "gpt-image-2.6-flare": 2,
  "gemini-nano-banana-3": 1,
  "muse-image-2": 2,
  "claude-opus-5-6": 1,
  "gpt-6.3-astra": 2,
};

const AGENT_LABELS: Record<string, string> = {
  "gpt-6.3-astra": "GPT-6.3 Astra",
  "claude-opus-5-6": "Claude Opus 5.6",
  "claude-sonnet-5-6": "Claude Sonnet 5.6",
};

// Default 4 models on /evals/: one representative from each provider/method for a balanced 2x2 start.
export const DEFAULT_MODEL_SLUGS = [
  "openai-gpt-image-2.6-sunburst-gpt-6.3-astra-medium",
  "elevenlabs-gemini-nano-banana-3-gpt-6.3-astra-medium",
  "chatgpt-gpt-6.3-astra-medium",
  "svg-claude-opus-5-6-high",
];

// Curated 2-up pairs for the landing page carousel, contrasting raster providers and code-drawn SVG.
const HOME_SHOWCASE_SLUGS: Record<string, [string, string]> = {
  "01-movies-on-the-pier": [
    "openai-gpt-image-2.6-sunburst-gpt-6.3-astra-medium",
    "svg-claude-opus-5-6-high",
  ],
  "02-pottery-shop-photo": [
    "openai-gpt-image-2.6-sunburst-gpt-6.3-astra-medium",
    "elevenlabs-gemini-nano-banana-3-gpt-6.3-astra-medium",
  ],
  "03-king-of-the-road": [
    "elevenlabs-gemini-nano-banana-3-gpt-6.3-astra-medium",
    "openai-gpt-image-2.6-sunburst-gpt-6.3-astra-medium",
  ],
  "04-camper-van-sticker": [
    "openai-gpt-image-2.6-sunburst-gpt-6.3-astra-medium",
    "svg-gpt-6.3-astra-xhigh",
  ],
  "05-pushpin": [
    "openai-gpt-image-2.6-sunburst-gpt-6.3-astra-medium",
    "svg-claude-opus-5-6-high",
  ],
};

const WEBSITE_DIR = findWebsiteDir();
const EVALS_DIR = path.resolve(WEBSITE_DIR, "../evaluations");

function parseCanvas(raw: unknown): [number, number] | null {
  if (
    Array.isArray(raw) &&
    raw.length === 2 &&
    typeof raw[0] === "number" &&
    typeof raw[1] === "number"
  ) {
    return [raw[0], raw[1]];
  }
  return null;
}

function aspectRatioFromCanvas(canvas: [number, number] | null): string {
  if (!canvas) return "1 / 1";
  const [w, h] = canvas;
  if (Math.abs(w - h) <= 16) return "1 / 1";
  if (w > h) return `${w} / ${h}`;
  return `${w} / ${h}`;
}

function parsePromptBlocks(prompt: string): EvalPromptBlock[] {
  const blocks: EvalPromptBlock[] = [];
  const paragraphs = prompt
    .replace(/\r\n/g, "\n")
    .trim()
    .split(/\n{2,}/);

  for (const chunk of paragraphs) {
    const lines = chunk
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    if (lines.length === 0) continue;

    let currentList: string[] = [];
    let currentLines: string[] = [];

    const flushText = () => {
      if (currentLines.length > 0) {
        blocks.push({ type: "paragraph", text: currentLines.join(" ") });
        currentLines = [];
      }
    };
    const flushList = () => {
      if (currentList.length > 0) {
        blocks.push({ type: "list", items: currentList });
        currentList = [];
      }
    };

    for (const line of lines) {
      if (line.startsWith("- ")) {
        flushText();
        currentList.push(line.slice(2).trim());
      } else {
        flushList();
        currentLines.push(line);
      }
    }
    flushText();
    flushList();
  }

  return blocks;
}

function compareRuns(a: EvalRun, b: EvalRun): number {
  const methodDelta = (METHOD_ORDER[a.method] ?? 99) - (METHOD_ORDER[b.method] ?? 99);
  if (methodDelta !== 0) return methodDelta;

  const modelA = a.model ? (MODEL_ORDER[a.model] ?? 50) : 0;
  const modelB = b.model ? (MODEL_ORDER[b.model] ?? 50) : 0;
  // On ElevenLabs, show ElevenLabs-distinct models (Nano Banana, Muse) before shared OpenAI models.
  if (a.method === "elevenlabs") {
    const elOrder: Record<string, number> = {
      "gemini-nano-banana-3": 1,
      "muse-image-2": 2,
      "gpt-image-2.6-sunburst": 3,
      "gpt-image-2.6-flare": 4,
    };
    const elDelta = (elOrder[a.model ?? ""] ?? 50) - (elOrder[b.model ?? ""] ?? 50);
    if (elDelta !== 0) return elDelta;
  } else if (modelA !== modelB) {
    return modelA - modelB;
  }

  return a.label.localeCompare(b.label) || a.slug.localeCompare(b.slug);
}

interface RawUsage {
  input_text_tokens?: number | null;
  input_image_tokens?: number | null;
  output_tokens?: number | null;
  credits?: number | null;
  cost?: number | null;
}

interface RawGeneration {
  method?: string;
  status?: string;
  usage?: RawUsage | null;
}

interface RawCall {
  mode: string;
  seconds: number;
  usage?: RawUsage | null;
  image?: string;
  preview?: string;
  width?: number;
  height?: number;
  generations?: RawGeneration[];
  svg?: {
    shapes?: number;
    bytes?: number;
  };
}

function loadRunsForTask(taskId: string, seedMedia: EvalTaskMedia | null): EvalRun[] {
  const dir = path.join(EVALS_DIR, "results", taskId);
  if (!fs.existsSync(dir)) return [];

  const runs: EvalRun[] = [];
  for (const slug of fs.readdirSync(dir).sort()) {
    if (slug.startsWith(".")) continue;
    const runDir = path.join(dir, slug);
    if (!fs.statSync(runDir).isDirectory()) continue;
    const resultPath = path.join(runDir, "result.json");
    if (!fs.existsSync(resultPath)) continue;

    const data = JSON.parse(fs.readFileSync(resultPath, "utf-8")) as {
      method: EvalMethod;
      model: string | null;
      label: string;
      agent_provider: string | null;
      agent_model: string | null;
      reasoning_effort: string | null;
      transparent: boolean;
      tool_version: string;
      finished: string;
      calls: RawCall[];
    };

    const calls = data.calls ?? [];
    if (calls.length === 0) continue;
    const last = calls[calls.length - 1];
    const finalRasterRel = last.preview || last.image;
    if (!finalRasterRel || !fs.existsSync(path.join(runDir, finalRasterRel))) continue;

    const totalSeconds = calls.reduce((sum, c) => sum + (c.seconds ?? 0), 0);

    let inputSum = 0;
    let hasInput = false;
    let outputSum = 0;
    let hasOutput = false;
    let agentCostSum = 0;
    let hasAgentCost = false;
    let genCount = 0;
    let imageCostSum = 0;
    let hasImageCost = false;
    let imageCreditsSum = 0;
    let hasImageCredits = false;

    for (const call of calls) {
      if (call.usage) {
        if (typeof call.usage.input_text_tokens === "number") {
          inputSum += call.usage.input_text_tokens + (call.usage.input_image_tokens ?? 0);
          hasInput = true;
        }
        if (typeof call.usage.output_tokens === "number") {
          outputSum += call.usage.output_tokens;
          hasOutput = true;
        }
        if (typeof call.usage.cost === "number") {
          agentCostSum += call.usage.cost;
          hasAgentCost = true;
        }
      }
      if (Array.isArray(call.generations)) {
        genCount += call.generations.length;
        for (const gen of call.generations) {
          if (gen.usage) {
            if (typeof gen.usage.cost === "number") {
              imageCostSum += gen.usage.cost;
              hasImageCost = true;
            }
            if (typeof gen.usage.credits === "number") {
              imageCreditsSum += gen.usage.credits;
              hasImageCredits = true;
            }
          }
        }
      }
    }

    const svgExists =
      data.method === "svg" &&
      typeof last.image === "string" &&
      last.image.endsWith(".svg") &&
      fs.existsSync(path.join(runDir, last.image));

    let beforeCardUrl: string | null = null;
    let beforeFullUrl: string | null = null;
    let beforeLabel: string | null = null;
    let finalLabel: string = COPY.evalsPage.cards.finalLabel;

    if (calls.length > 1) {
      const firstRel = calls[0].preview || calls[0].image;
      if (firstRel && fs.existsSync(path.join(runDir, firstRel))) {
        beforeCardUrl = withBase(`evals-data/${taskId}/${slug}/step-1-card.webp`);
        beforeFullUrl = withBase(`evals-data/${taskId}/${slug}/step-1.webp`);
        beforeLabel = COPY.evalsPage.cards.stepOneLabel;
        finalLabel = COPY.evalsPage.cards.finalLabel;
      }
    } else if (seedMedia?.imageUrl) {
      beforeCardUrl = seedMedia.cardUrl ?? seedMedia.imageUrl;
      beforeFullUrl = seedMedia.imageUrl;
      beforeLabel = COPY.evalsPage.cards.originalLabel;
      finalLabel = COPY.evalsPage.cards.editedLabel;
    }

    runs.push({
      slug,
      taskId,
      method: data.method,
      methodLabel: METHOD_LABELS[data.method] ?? data.method,
      model: data.model,
      label: data.method === "chatgpt" ? COPY.evalsPage.chatgptRunLabel : data.label,
      agentProvider: data.agent_provider,
      agentModel: data.agent_model,
      agentLabel: data.agent_model ? (AGENT_LABELS[data.agent_model] ?? data.agent_model) : null,
      reasoningEffort: data.reasoning_effort,
      transparent: Boolean(data.transparent),
      toolVersion: data.tool_version,
      finished: data.finished,
      width: last.width ?? 1024,
      height: last.height ?? 1024,
      totalSeconds,
      callCount: calls.length,
      generationCount: genCount,
      inputTokens: hasInput ? inputSum : null,
      outputTokens: hasOutput ? outputSum : null,
      imageCost: hasImageCost ? imageCostSum : null,
      imageCredits: hasImageCredits ? imageCreditsSum : null,
      agentCost: hasAgentCost ? agentCostSum : null,
      svgShapes: last.svg?.shapes ?? null,
      svgBytes: last.svg?.bytes ?? null,
      cardUrl: withBase(`evals-data/${taskId}/${slug}/card.webp`),
      finalUrl: withBase(`evals-data/${taskId}/${slug}/final.webp`),
      svgUrl: svgExists ? withBase(`evals-data/${taskId}/${slug}/final.svg`) : null,
      beforeCardUrl,
      beforeFullUrl,
      beforeLabel,
      finalLabel,
    });
  }

  return runs.sort(compareRuns);
}

export function loadEvalTasks(): EvalTask[] {
  const tasksDir = path.join(EVALS_DIR, "tasks");
  if (!fs.existsSync(tasksDir)) return [];

  const tasks: EvalTask[] = [];
  for (const filename of fs.readdirSync(tasksDir).sort()) {
    if (!filename.endsWith(".toml")) continue;
    const id = filename.replace(/\.toml$/, "");
    const numberMatch = id.match(/^(\d+)-/);
    const number = numberMatch ? numberMatch[1] : String(tasks.length + 1).padStart(2, "0");

    const parsed = parseToml(
      fs.readFileSync(path.join(tasksDir, filename), "utf-8"),
    ) as Record<string, unknown>;

    const budgets = parsed.budgets as Record<string, unknown> | undefined;
    const svgCanvas = parseCanvas(budgets?.canvas);
    const rawCalls = (parsed.calls as Array<Record<string, unknown>>) ?? [];
    const steps: EvalTaskStep[] = rawCalls.map((call, index) => {
      const mode = String(call.mode ?? "create") as EvalStepMode;
      const prompt = String(call.prompt ?? "").trim();
      const promptLabel = COPY.evalsPage.promptsDrawer.promptLabel;
      return {
        index: index + 1,
        mode,
        label: rawCalls.length === 1 ? promptLabel : `${promptLabel} ${index + 1}`,
        prompt,
        blocks: parsePromptBlocks(prompt),
        references: Array.isArray(call.references)
          ? call.references.map((item) => String(item))
          : [],
      };
    });

    const media: EvalTaskMedia[] = [];
    const refPaths = new Set<string>();
    for (const step of steps) {
      for (const ref of step.references) {
        refPaths.add(ref);
      }
    }
    for (const ref of refPaths) {
      const src = path.join(tasksDir, ref);
      const isImage = fs.existsSync(src) && /\.(png|jpe?g|webp)$/i.test(src);
      media.push({
        kind: "reference",
        label: path.basename(ref),
        imageUrl: isImage ? withBase(`evals-data/tasks/ref-${slugifyAsset(ref)}.webp`) : null,
        cardUrl: isImage ? withBase(`evals-data/tasks/ref-${slugifyAsset(ref)}.webp`) : null,
      });
    }

    let seedMedia: EvalTaskMedia | null = null;
    const seeds = Array.isArray(parsed.seeds) ? parsed.seeds.map(String) : [];
    for (const seed of seeds) {
      const src = path.join(tasksDir, seed);
      const isImage = fs.existsSync(src) && /\.(png|jpe?g|webp)$/i.test(src);
      const entry: EvalTaskMedia = {
        kind: "seed",
        label: path.basename(seed),
        imageUrl: isImage ? withBase(`evals-data/tasks/seed-${slugifyAsset(seed)}.webp`) : null,
        cardUrl: isImage ? withBase(`evals-data/tasks/seed-${slugifyAsset(seed)}-card.webp`) : null,
      };
      media.push(entry);
      if (!seedMedia) seedMedia = entry;
    }

    tasks.push({
      id,
      number,
      title: String(parsed.title ?? id),
      name: String(parsed.name ?? id),
      transparent: Boolean(parsed.transparent),
      svgCanvas,
      aspectRatio: aspectRatioFromCanvas(svgCanvas),
      media,
      steps,
      runs: loadRunsForTask(id, seedMedia),
    });
  }

  return tasks;
}

export function buildModelCatalog(tasks: EvalTask[]): ModelCatalogGroup[] {
  const seen = new Map<string, EvalRun>();
  for (const task of tasks) {
    for (const run of task.runs) {
      if (!seen.has(run.slug)) {
        seen.set(run.slug, run);
      }
    }
  }

  const ordered = [...seen.values()].sort(compareRuns);
  const defaultSet = new Set(DEFAULT_MODEL_SLUGS);
  const byMethod = new Map<EvalMethod, ModelCatalogItem[]>();

  for (const run of ordered) {
    const list = byMethod.get(run.method) ?? [];
    const detail =
      run.method === "svg"
        ? (run.reasoningEffort ?? "")
        : run.method === "chatgpt" && run.agentLabel
          ? `${run.agentLabel} (${run.reasoningEffort ?? "default"})`
          : "";
    list.push({
      slug: run.slug,
      method: run.method,
      methodLabel: run.methodLabel,
      label: run.label,
      detail,
      isDefault: defaultSet.has(run.slug),
    });
    byMethod.set(run.method, list);
  }

  const methods: EvalMethod[] = ["openai", "elevenlabs", "chatgpt", "svg"];
  return methods
    .filter((m) => (byMethod.get(m)?.length ?? 0) > 0)
    .map((m) => ({
      method: m,
      label: METHOD_LABELS[m],
      items: byMethod.get(m) ?? [],
    }));
}

export function pickShowcaseRuns(task: EvalTask): EvalRun[] {
  const preferred = HOME_SHOWCASE_SLUGS[task.id];
  if (preferred) {
    const picked = preferred
      .map((slug) => task.runs.find((r) => r.slug === slug))
      .filter((r): r is EvalRun => Boolean(r));
    if (picked.length === 2) return picked;
  }
  return task.runs.slice(0, 2);
}

export function formatCost(cost: number): string {
  if (cost < 0.01) return `$${cost.toFixed(3)}`;
  return `$${cost.toFixed(2)}`;
}

export function formatDuration(seconds: number): string {
  const rounded = Math.round(seconds);
  const hours = Math.floor(rounded / 3600);
  const minutes = Math.floor((rounded % 3600) / 60);
  const secs = rounded % 60;
  if (hours > 0) {
    return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  }
  if (minutes > 0) {
    return secs > 0 ? `${minutes}m ${secs}s` : `${minutes}m`;
  }
  return `${secs}s`;
}

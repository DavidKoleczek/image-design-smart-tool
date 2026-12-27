import type { ImageMethod, ImageRunStatus, ImageUsage } from "@/api/types";

const dollars = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});
const count = new Intl.NumberFormat();
const tenths = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });

const METHODS: Record<ImageMethod, string> = {
  openai: "OpenAI API",
  chatgpt: "Codex",
  elevenlabs: "ElevenLabs",
  svg: "SVG",
  imported: "imported",
};

const STATUS_LABELS: Record<ImageRunStatus, string> = {
  running: "Working",
  done: "Done",
  failed: "Failed",
  cancelled: "Stopped",
  "timed-out": "Timed out",
};

export function statusLabel(status: ImageRunStatus): string {
  return STATUS_LABELS[status];
}

export function failed(status: ImageRunStatus): boolean {
  return status === "failed" || status === "timed-out";
}

/** A width and height in pixels, with the multiplication sign between them. */
export function dimensions(width: number, height: number): string {
  return `${width} \u00d7 ${height}`;
}

/** What made a version, as the app names the method. */
export function methodLabel(method: ImageMethod): string {
  return METHODS[method];
}

/** A whole number with its thousands apart, such as "10,000". */
export function countLabel(value: number): string {
  return count.format(value);
}

/** What images cost in ElevenLabs's credits, such as "152.7 credits" or "1 credit". */
export function creditsLabel(credits: number): string {
  return `${tenths.format(credits)} ${credits === 1 ? "credit" : "credits"}`;
}

/** What a run used: credits, else dollars when it reported them, its tokens otherwise, and nothing when none. */
export function usageLabel(usage: ImageUsage | null): string | null {
  if (usage === null) {
    return null;
  }
  if (usage.credits != null) {
    return creditsLabel(usage.credits);
  }
  if (usage.cost !== null) {
    return usage.cost > 0 && usage.cost < 0.01
      ? "under $0.01"
      : dollars.format(usage.cost);
  }
  const tokens =
    usage.input_text_tokens + usage.input_image_tokens + usage.output_tokens;
  return tokens > 0 ? `${count.format(tokens)} tokens` : null;
}

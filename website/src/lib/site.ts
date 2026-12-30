import { COPY } from "../copy";

export const SITE_NAME = COPY.site.name;
export const SITE_TAGLINE = COPY.home.hero.leadLines.join(" ");

export const SEO_TITLE = COPY.seo.title;
export const SEO_DESCRIPTION = COPY.seo.description;
export const EVALS_SEO_TITLE = COPY.seo.evalsTitle;
export const EVALS_SEO_DESCRIPTION = COPY.seo.evalsDescription;
export const OG_IMAGE_ALT = COPY.seo.ogImageAlt;

export const REPO_URL = "https://github.com/DavidKoleczek/image-design-smart-tool";
export const DOCS_URL = `${REPO_URL}/blob/main/docs/01-index.md`;
export const RELEASES_URL = `${REPO_URL}/releases/latest`;
export const AMPLIFIER_SMART_TOOLS_URL =
  "https://microsoft.github.io/amplifier-smart-tools/";
export const DEMO_VIDEO_URL =
  "https://github.com/user-attachments/assets/8aa0c441-6283-463e-94a5-46f8da648919";

export const INSTALL_PROMPT = `${COPY.home.hero.install.agentPromptPrefix} ${REPO_URL} ${COPY.home.hero.install.agentPromptSuffix}`;

export function withBase(path: string): string {
  const base = import.meta.env.BASE_URL.endsWith("/")
    ? import.meta.env.BASE_URL
    : `${import.meta.env.BASE_URL}/`;
  const clean = path.replace(/^\/+/, "");
  return `${base}${clean}`;
}

export function absoluteUrl(path: string, site: URL | undefined): string {
  const origin = site ?? new URL("https://davidkoleczek.github.io");
  return new URL(withBase(path), origin).toString();
}

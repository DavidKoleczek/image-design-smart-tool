import {
  DIALOG_TIMEOUT_MS,
  START_TIMEOUT_MS,
  call,
  structuredFrom,
} from "@/api/client";
import type {
  DesignRequest,
  DrawRequest,
  ImageMethods,
  ImageRequest,
  ImageRequestPreview,
  SentMark,
  SentReference,
  StartedRequest,
} from "@/api/types";

const GENERATE_TOOLS = {
  openai: "generate_openai_image",
  chatgpt: "generate_chatgpt_image",
  elevenlabs: "generate_elevenlabs_image",
};
const PREVIEW_TOOLS = {
  openai: "preview_openai_image_request",
  chatgpt: "preview_chatgpt_image_request",
  elevenlabs: "preview_elevenlabs_image_request",
};

/** The ways of making an image, whether each is set up on this machine, and what each takes. */
export async function listImageMethods(): Promise<ImageMethods> {
  return (await structuredFrom("list_image_methods", {})) as ImageMethods;
}

/** Start creating or editing an image. It answers once the run has started. */
export async function generateImage(
  request: ImageRequest,
): Promise<StartedRequest> {
  return (await structuredFrom(
    GENERATE_TOOLS[request.method],
    request.arguments,
    START_TIMEOUT_MS,
  )) as StartedRequest;
}

/** What the request would send, worked out by the library without sending it. */
export async function previewImageRequest(
  request: ImageRequest,
): Promise<ImageRequestPreview> {
  return (await structuredFrom(
    PREVIEW_TOOLS[request.method],
    request.arguments,
  )) as ImageRequestPreview;
}

/** Start drawing or changing an SVG. It answers once the agent has started. */
export async function drawSvgImage(
  request: DrawRequest,
): Promise<StartedRequest> {
  return (await structuredFrom(
    "draw_svg_image",
    request,
    START_TIMEOUT_MS,
  )) as StartedRequest;
}

/** Start the agent on an image. It answers once the agent has started. */
export async function designImage(
  request: DesignRequest,
): Promise<StartedRequest> {
  return (await structuredFrom(
    "design_image",
    request,
    START_TIMEOUT_MS,
  )) as StartedRequest;
}

/** Leave a message for the agent working on an image, which it gets while it works. */
export async function steerImage(request: {
  name: string;
  message: string;
  references?: SentReference[];
  marks?: SentMark[];
}): Promise<void> {
  await call("steer_image", request);
}

/** Leave a message for the agent drawing the SVG, which it gets while it works. */
export async function steerSvgImage(request: {
  name: string;
  message: string;
  references?: SentReference[];
  marks?: SentMark[];
}): Promise<void> {
  await call("steer_svg_image", request);
}

/**
 * Render a drawing, or one of its versions, where the person says in the save dialog on the machine the app runs on.
 * Returns the file written, or null when they cancel.
 */
export async function exportSvgImage(request: {
  name: string;
  version?: string;
  format: string;
  scale: number;
}): Promise<string | null> {
  const structured = await structuredFrom(
    "export_svg_image",
    request,
    DIALOG_TIMEOUT_MS,
  );
  return typeof structured.path === "string" ? structured.path : null;
}

/** Stop the run working on the image, whoever started it. */
export async function cancelImage(name: string): Promise<void> {
  await call("cancel_image", { name });
}

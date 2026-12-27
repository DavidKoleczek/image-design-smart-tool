/** `ImageRunStatus` in schemas.py. */
export type ImageRunStatus =
  "running" | "done" | "failed" | "cancelled" | "timed-out";

/** `ImageProvider` in schemas.py: who serves the image models. */
export type ImageProvider = "openai" | "chatgpt" | "elevenlabs";

/** `ImageModelChoice` in schemas.py: an image model at the provider that serves it. */
export type ImageModelChoice = {
  provider: ImageProvider;
  /** The same at every provider that has the model; null for ChatGPT, which chooses its own. */
  model: string | null;
};

/** `ImageMethod` in schemas.py: what made a version. */
export type ImageMethod = ImageProvider | "svg" | "imported";

/** `ImageUsage` in schemas.py. */
export type ImageUsage = {
  input_text_tokens: number;
  input_image_tokens: number;
  output_tokens: number;
  /** For ElevenLabs, the credits the image was priced at. */
  credits?: number | null;
  /** US dollars; null when the run reported none. */
  cost: number | null;
};

/** The fields of `ImageVersion` in schemas.py that the view reads. */
export type ImageVersion = {
  /** v1, v2, and so on. */
  id: string;
  width: number;
  height: number;
  /** More than 1 for an animation. */
  frames: number;
  sha256: string;
  /** Where it is kept, on the machine the app runs on. */
  file: string;
  method: ImageMethod;
  run_id: string | null;
  /** ISO 8601. */
  created: string;
};

/** The fields of `ImageRunRecord` in schemas.py that the view reads. */
export type ImageRun = {
  id: string;
  method: ImageMethod;
  prompt: string;
  /** The settings it was sent with, by the names the method records them under. */
  request: Record<string, unknown>;
  /** Who asked, such as `app`; null when the caller did not say. */
  origin: string | null;
  /** For a drawing, what ran its agent. */
  agent_provider: string | null;
  /** For a drawing, the agent's session, which a later run can continue. */
  session_id: string | null;
  /** The versions it has made so far. */
  versions: string[];
  /** ISO 8601. */
  started: string;
  /** Why it failed or timed out, as the library words it. */
  error: string | null;
};

/** The fields of `ImageSummary` in schemas.py that the view reads. */
export type ImageSummary = {
  /** The image's path in the directory, with forward slashes. */
  name: string;
  /** Names what is kept for the image, and stays the same when it moves; null for a file nothing is kept for. */
  id: string | null;
  /** The image's file, on the machine the app runs on. */
  path: string;
  /** Of the image's file; null when it has none, or one that cannot be read. */
  width: number | null;
  height: number | null;
  frames: number | null;
  /** When the file was last written, ISO 8601. */
  modified: string | null;
  /** Of the file's content; null when it has no file. */
  sha256: string | null;
  /** The version in the image's file; null when the file was changed by hand since, or has no versions. */
  current: string | null;
  versions: ImageVersion[];
  /** Of its last run, leaving out drafts, which leave its file as it is. */
  status: ImageRunStatus | null;
  last_run: ImageRun | null;
  /** The agent's last run on the image's conversation; left out by a server that has no agent for images. */
  design?: {
    run_id: string;
    status: ImageRunStatus;
    /** ISO 8601. */
    started: string;
  } | null;
  /** The drafts going on it now, by their run ids; left out by a server that makes no drafts. */
  drafting?: string[];
};

/** `ImageEvent` in schemas.py. */
export type ImageEvent = {
  /** ISO 8601. */
  time: string;
  run_id: string;
  kind:
    | "started"
    | "sent"
    | "preview"
    | "agent"
    | "steered"
    | "version"
    | "draft"
    | "finished"
    | "failed";
  text: string;
  data: Record<string, unknown>;
};

/** `ImageActivity` in schemas.py. */
export type ImageActivity = {
  name: string;
  events: ImageEvent[];
  status: ImageRunStatus | null;
  /** Pass as `after` to read only what happens from here on. */
  cursor: string | null;
};

/** The fields of `ImageView` in schemas.py that the view reads. */
export type ImageView = ImageSummary & {
  /** The version asked for, else the image's file; null when it has no file that can be read. */
  viewed: {
    /** In order. A still image has one. */
    frames: { index: number; duration_ms: number }[];
  } | null;
};

/** `ElevenLabsFlow` in schemas.py. */
export type ElevenLabsFlow = { id: string; name: string; url: string };

/** `ElevenLabsCredits` in schemas.py: an account's credits, as last read, which is before each image is made. */
export type ElevenLabsCredits = {
  used: number;
  limit: number;
  /** ISO 8601, when `used` starts over, and when they were read. */
  resets: string | null;
  read: string;
};

/** `AppImages` in schemas.py. */
export type ImageListing = {
  /** The top-level directory of the person's project, whose .image-design is `directory`. */
  workspace: string;
  directory: string;
  data_directory: string;
  images: ImageSummary[];
  /** Every folder in the directory, by its path with forward slashes, whether or not it holds an image. */
  folders: string[];
  /** The image the app showed last; null when it has shown none, or that image is gone. */
  shown: string | null;
  /** The images with no file that `relinkImage` can point at the file that may be theirs. */
  likely: ImageMove[];
  unreadable: string[];
  /** The ElevenLabs flow the images are made on, and the account's credits; null before the first made there. */
  flow: ElevenLabsFlow | null;
  credits: ElevenLabsCredits | null;
};

/** `ImageMove` in schemas.py: an image whose file is under another name than the tool has for it. */
export type ImageMove = { name: string; new_name: string };

/** `ImageRefusal` in schemas.py: a file the app would not bring in, and which failure it was, as `describe` words them. */
export type RefusedFile = {
  name: string;
  reason: string | null;
  message: string;
};

/** `ImageImports` in schemas.py: what came in from files and folders on the machine the app runs on. */
export type ImageImports = {
  images: ImageSummary[];
  /** The folders made for the folders that came in, by their paths in the directory. */
  folders: string[];
  refused: RefusedFile[];
};

/** `RecentWorkspace` in schemas.py. */
export type RecentWorkspace = { path: string; missing: boolean };

/** `AppWorkspaces` in schemas.py. */
export type AppWorkspaces = {
  /** Null before one is picked, or once its folder is gone. */
  current: string | null;
  /** Newest first. */
  recent: RecentWorkspace[];
};

/** `PaneLayout` in schemas.py. */
export type PaneLayout = { size: number | null; open: boolean };

/** `AppLayout` in schemas.py. */
export type AppLayout = { images: PaneLayout; request: PaneLayout };

/** `ImagesView` in schemas.py: Your images as a file tree with columns, or as a grid of previews. */
export type ImagesView = "details" | "grid";

/** `ImagesSort` in schemas.py: Your images by name, or the latest changed first. */
export type ImagesSort = "name" | "latest";

/** `DialogSize` in schemas.py: in pixels, null for the dialog's own. */
export type DialogSize = { width: number | null; height: number | null };

/** `AppSettings` in schemas.py. */
export type AppSettings = {
  theme: "system" | "light" | "dark";
  images_view: ImagesView;
  images_sort: ImagesSort;
  advanced: boolean;
  wide: AppLayout;
  medium: AppLayout;
  /** The dialogs the person resized, by the name each has in the view. */
  dialogs: Record<string, DialogSize>;
};

/** `AppMethod` in schemas.py: an image model, or drawing an SVG. */
export type AppMethod = "model" | "svg";

/** `ImageMethodSetup` in schemas.py. */
export type MethodSetup = {
  /** Whether what it needs is installed and configured on this machine. */
  ready: boolean;
  /** What to set up, when it is not ready. */
  problem: string | null;
  /** The extensions the name of an image it makes can end in. */
  formats: string[];
};

/** The fields of `OpenAIImageMethod` in schemas.py that the view reads. */
export type OpenAIImageMethod = MethodSetup & {
  models: { id: string; label: string }[];
  default_model: string;
  qualities: string[];
  complexities: string[];
  backgrounds: string[];
  /** The images a request can send, counting the image being edited. */
  max_images: number;
  max_previews: number;
  /** The fewest and the most frames an animation can have. */
  frames: [number, number];
  /** The shortest and the longest a frame can show, in milliseconds. */
  frame_ms: [number, number];
};

/** The fields of `IntelligenceModel` in schemas.py that the view reads. */
export type IntelligenceModel = {
  agent_provider: string;
  id: string;
  label: string;
  reasoning_efforts: string[];
};

/** The fields of `ChatGPTImageMethod` in schemas.py that the view reads. */
export type ChatGPTImageMethod = MethodSetup & {
  /** The Codex models that can carry the request. */
  models: IntelligenceModel[];
  default_model: string;
  default_reasoning_effort: string;
  /** The images a request can send, counting the image being edited and its marked copy. */
  max_images: number;
};

/** `ImageSetting` in schemas.py: a setting of an image model that takes one of a few values. */
export type ImageSetting =
  | "aspect_ratio"
  | "resolution"
  | "quality"
  | "complexity"
  | "background"
  | "thinking_level";

/** `ElevenLabsImageModel` in schemas.py. */
export type ElevenLabsImageModel = {
  id: string;
  label: string;
  /** The values of each setting it takes. */
  settings: Partial<Record<ImageSetting, string[]>>;
  /** Whether it takes an exact width and height in place of an aspect ratio and a resolution. */
  custom_size: boolean;
  formats: string[];
  /** How many frames an animation can have; empty when it makes none. */
  frames: number[];
  /** The images a request can send, counting the image being edited and its marked copy. */
  max_images: number;
};

/** `ElevenLabsImageMethod` in schemas.py. */
export type ElevenLabsImageMethod = MethodSetup & {
  models: ElevenLabsImageModel[];
  default_model: string;
  /** The shortest and the longest a frame can show, in milliseconds. */
  frame_ms: [number, number];
};

/** `IntelligenceChoice` in schemas.py: an agent provider, its model, and the reasoning effort. */
export type IntelligenceChoice = {
  agent_provider: string;
  model: string;
  reasoning_effort: string;
};

/** The fields of `SvgImageMethod` in schemas.py that the view reads. */
export type SvgImageMethod = MethodSetup & {
  /** Those of the agent providers that are installed. */
  models: IntelligenceModel[];
  default: IntelligenceChoice;
  default_canvas: [number, number];
  /** The extensions a drawing can be exported to. */
  export_formats: string[];
};

/** `DesignImageMethod` in schemas.py: the agent that writes the image calls, which the other methods make. */
export type DesignImageMethod = MethodSetup & {
  /** Those of the agent providers that are installed. */
  models: IntelligenceModel[];
  default: IntelligenceChoice;
  /** Every image model the agent can be given, in the order one is picked when none is. */
  image_models: ImageModelChoice[];
  /** What the agent makes its images with when none is picked: the first of `image_models` that is set up. */
  default_image_model: ImageModelChoice;
};

/** `ImageMethods` in schemas.py. */
export type ImageMethods = {
  openai: OpenAIImageMethod;
  chatgpt: ChatGPTImageMethod;
  elevenlabs: ElevenLabsImageMethod;
  svg: SvgImageMethod;
  design: DesignImageMethod;
};

/** `AppImageRequest` in schemas.py: what was last picked for a request to an image model. */
export type AppImageRequest = {
  /** Null for the first that is set up. */
  provider: ImageProvider | null;
  /** An image model's id. The provider's default goes for one it does not have, and for null. */
  model: string | null;
  /** Width and height; null for the service's choice, on an edit the image's own size. */
  size: [number, number] | null;
  quality: string;
  /** The extension a new still image's name ends in. */
  format: string;
  background: string;
  /** `AppImageKind` in schemas.py: what a new image is. */
  kind: "image" | "animation";
  /** A new animation's width and height; null for the service's choice. */
  frame_size: [number, number] | null;
  /** How many frames a new animation has, and how long each shows in milliseconds. */
  frames: number;
  frame_ms: number;
  /** Null for the service's choice. */
  complexity: string | null;
  compression: number;
  /** Of a new image, at ElevenLabs; null for the tool's choice. */
  aspect_ratio: string | null;
  resolution: string | null;
  /** Null for the service's choice. */
  thinking_level: string | null;
  /** The Codex model that carries a request to ChatGPT; null for the default. */
  codex_model: string | null;
  reasoning_effort: string | null;
};

/** `AppSvgRequest` in schemas.py: what was last picked for drawing an SVG. */
export type AppSvgRequest = {
  /** Null for the default, here and below. */
  agent_provider: string | null;
  model: string | null;
  reasoning_effort: string | null;
  /** A new drawing's width and height. */
  canvas: [number, number] | null;
  /** Null for no limit, here and below. */
  max_bytes: number | null;
  timeout_seconds: number | null;
};

/** `AppDesignRequest` in schemas.py: what was last picked for the image's agent. */
export type AppDesignRequest = {
  /** Null for the default, here and below. */
  agent_provider: string | null;
  model: string | null;
  reasoning_effort: string | null;
  /** Where it makes its images, and the image model it makes them with. */
  image_provider: ImageProvider | null;
  image_model: string | null;
  /** The shape it gives a new image, where the image model takes it; null for its own choice, here and below. */
  size: [number, number] | null;
  aspect_ratio: string | null;
  resolution: string | null;
  /** What it passes to its calls, on an edit too. */
  quality: string | null;
  complexity: string | null;
  background: string | null;
  thinking_level: string | null;
};

/** `Mark` in schemas.py, as a request sends one: its points are fractions of the image from its top left. */
export type SentMark = {
  shape: "circle" | "box" | "arrow" | "sketch";
  points: [number, number][];
  /** For a sketch of several strokes, each stroke after the first. */
  strokes?: [number, number][][];
  color: string;
  /** What the person wrote at it. */
  note?: string;
  /** Whether its number is drawn beside it; not by default. */
  numbered?: boolean;
};

/**
 * A reference as a request names it: a path the app offers, with the frame to send when only one frame of an
 * animation goes, or the upload holding a file the view sent.
 */
export type SentReference =
  { path: string; frame?: number } | { upload: string };

/** `ReferenceEntry` in schemas.py: an image file the app offers as a reference. */
export type ReferenceEntry = {
  name: string;
  path: string;
  /** Null for a drawing, or a file that could not be read. */
  width: number | null;
  height: number | null;
};

/** `FolderReference` in schemas.py: an image in a pinned folder, or in a folder inside it. */
export type FolderReference = ReferenceEntry & {
  /** The folder it is in, from the pinned one, with forward slashes; empty for the top. */
  folder: string;
};

/** `ReferenceFolderPage` in schemas.py: some of the images in a pinned folder, in the order it lists them. */
export type ReferenceFolderPage = {
  entries: FolderReference[];
  /** Where the next page starts; null once every image is listed. */
  after: string | null;
};

/** `ReferenceLibrary` in schemas.py. */
export type ReferenceLibrary = {
  pinned: ReferenceEntry[];
  /** What requests sent from the app were given, newest first. */
  used: ReferenceEntry[];
};

/** `AppFolder` in schemas.py: a pinned folder, which lists its images in the app or opens the file dialog in it. */
export type AppFolder = { path: string; shows: "files" | "dialog" };

/** `AppTab` in schemas.py: an image open in a tab, which is a preview until something is done in it. */
export type AppTab = { name: string; preview: boolean };

/** What guides a request besides its prompt. */
export type RequestGuides = {
  references?: SentReference[];
  marks?: SentMark[];
};

/** What the request tools take, as `generate_openai_image` and the others in lib.py name them. */
export type ImageRequest =
  | {
      method: "openai";
      arguments: RequestGuides & {
        /** The upload holding the mask. */
        mask?: string;
        prompt: string;
        name: string;
        version?: string;
        /** The frame of the animation being edited that is sent. */
        frame?: number;
        model: string;
        size?: [number, number];
        quality: string;
        complexity?: string;
        background: string;
        compression?: number;
        /** For an animation; left out of an edit to keep its own. */
        frames?: number;
        frame_ms?: number;
        previews: number;
      };
    }
  | {
      method: "chatgpt";
      arguments: RequestGuides & {
        prompt: string;
        name: string;
        version?: string;
        transparent: boolean;
        model?: string;
        reasoning_effort?: string;
      };
    }
  | {
      method: "elevenlabs";
      arguments: RequestGuides & {
        prompt: string;
        name: string;
        version?: string;
        frame?: number;
        model: string;
        size?: [number, number];
        /** For an animation; left out of an edit to keep its own. */
        frames?: number;
        frame_ms?: number;
      } & Partial<Record<ImageSetting, string>>;
    };

/** What `draw_svg_image` takes, as lib.py names it. A budget left out of an edit keeps the drawing's. */
export type DrawRequest = RequestGuides & {
  prompt: string;
  name: string;
  canvas?: [number, number];
  max_bytes?: number | null;
  resume_session: boolean;
  agent_provider: string;
  model: string;
  reasoning_effort: string;
  /** Null for no limit. */
  timeout_seconds: number | null;
};

/** What `design_image` takes: a message to the agent that creates or edits the image, and what goes with it. */
export type DesignRequest = RequestGuides & {
  prompt: string;
  name: string;
  /** The upload holding the mask. */
  mask?: string;
  version?: string;
  frame?: number;
  resume_session: boolean;
  /** Where the agent makes its images, and the image model it makes them with, none for ChatGPT. */
  image_provider: ImageProvider;
  image_model?: string;
  /** What it passes to its calls; left out for its own choice. */
  size?: [number, number];
  agent_provider: string;
  model: string;
  reasoning_effort: string;
} & Partial<Record<ImageSetting, string>>;

/** What a started request answers with. */
export type StartedRequest = {
  name: string;
  run_id: string;
  /** Where each reference it was given is offered from now, in order: an upload it took, from the run's own copy. */
  references: string[];
};

/** `ImageRequestPreview` in schemas.py: what a request would send. */
export type ImageRequestPreview = {
  method: ImageMethod;
  name: string;
  /** Whether an image with that name exists, so the request edits it. */
  edits: boolean;
  /** The prompt as the image model receives it. */
  prompt: string;
  /** What the tool adds after the prompt as written; null when it adds nothing. */
  added: string | null;
  images: {
    role: "source" | "marked-copy" | "reference" | "marks" | "mask";
    path: string | null;
  }[];
  parameters: Record<string, string | number | boolean>;
};

/** `AppState` in schemas.py. */
export type AppState = {
  method: AppMethod;
  request: AppImageRequest;
  svg: AppSvgRequest;
  design: AppDesignRequest;
  /** The folders closed in Your images, by their paths. */
  closed_folders: string[];
  /** The image files pinned as references, by their paths, newest first. */
  pins: string[];
  folders: AppFolder[];
  /** The images open in tabs, in the order they show. */
  tabs: AppTab[];
};

/** `OpenAIKeyStatus` in schemas.py: where the OpenAI API key comes from. The key itself never reaches the view. */
export type OpenAIKeyStatus = {
  /** What requests are sent with: the environment's key, which wins, or the saved one; null for no key. */
  source: "environment" | "saved" | null;
  /** Whether a key is saved, also when the environment's is the one used. */
  saved: boolean;
};

/** `ImageDesignConfig` in schemas.py: the person's defaults for the tool, the same in every workspace. */
export type ImageDesignConfig = {
  /** The image models the image's agent picks from, in order, when it is given none. Those left out follow. */
  design_image_models: ImageModelChoice[];
};

/** `AppFolders` in schemas.py: where the app keeps what it remembers. */
export type AppFolders = {
  /** The person's settings and the workspaces they opened, the same everywhere. */
  settings: string;
};

/** `AgentProviderStatus` in schemas.py. */
export type AgentProviderStatus = {
  agent_provider: string;
  installed: boolean;
  signed_in: boolean;
  /** How, in the runtime's own words; null when not signed in. */
  signed_in_with: string | null;
  /** What keeps it from running and how to fix that, worded for an agent; null when it can run. */
  problem: string | null;
};

/** The fields of `ImageProviderStatus` in schemas.py that the view reads. */
export type ImageProviderStatus = {
  image_provider: ImageProvider;
  /** Whether an image can be made there from this machine. */
  ready: boolean;
};

/** `SkillMode` in schemas.py: how an agent with a folder of its own gets the skill, a link or a copy of its own. */
export type SkillMode = "symlink" | "copy";

/** `WindowsApp` in schemas.py: the Windows app by the clock, when it is what started the server. */
export type WindowsApp = {
  version: string;
  /** The newer version there is to update to. */
  update: string | null;
  updating: boolean;
  start_at_sign_in: boolean;
  /** Its Agent Skill, when it is installed. */
  skill: {
    /** The agents it is for, as the skills CLI names them. */
    agents: string[];
    mode: SkillMode;
  } | null;
};

/** `SkillAgent` in schemas.py: an agent the skills CLI knows, which the Agent Skill can be installed for. */
export type SkillAgent = {
  id: string;
  name: string;
  /** Where it reads its skills from. */
  folder: string;
  /** Whether it reads the shared folder, which always has the skill. */
  shares: boolean;
  /** Whether it is on this computer. */
  detected: boolean;
};

/** `SkillAgents` in schemas.py. */
export type SkillAgents = {
  /** The person's folder, which the agents' folders are in. */
  home: string;
  shared: string;
  agents: SkillAgent[];
  /** The ids of the agents on this computer that have the skill. */
  installed: string[];
};

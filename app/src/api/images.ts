import {
  DELETE_TIMEOUT_MS,
  DIALOG_TIMEOUT_MS,
  START_TIMEOUT_MS,
  call,
  readBlobResource,
  structuredFrom,
} from "@/api/client";
import type {
  ImageActivity,
  ImageImports,
  ImageListing,
  ImageSummary,
  ImageView,
} from "@/api/types";
import { AppError } from "@/lib/errors";

const LIST_TOOL = "list_images";
const IMAGE_FILE_PREFIX = "image-design://images/";
const IMAGE_VERSION_PREFIX = "image-design://versions/";
const IMAGE_THUMBNAIL_PREFIX = "image-design://thumbnails/";
const IMAGE_FRAME_PREFIX = "image-design://frames/";
const FRAME_THUMBNAIL_PREFIX = "image-design://frame-thumbnails/";
const RUN_PREVIEW_PREFIX = "image-design://previews/";
// In the URI of a thumbnail or a frame, names the image file where a version id would be.
const FILE = "file";

function readImage(prefix: string, path: string): Promise<string> {
  const uri = `${prefix}${path.split("/").map(encodeURIComponent).join("/")}`;
  return readBlobResource(uri, "image/png");
}

/** The images in the app's workspace, in name order, and the one the app showed last. */
export async function listImages(): Promise<ImageListing> {
  const structured = await structuredFrom(LIST_TOOL, {});
  if (!Array.isArray(structured.images)) {
    throw new AppError(
      `\`${LIST_TOOL}\` returned no images. Check that the server is this version of Image Design.`,
    );
  }
  return structured as ImageListing;
}

/** Record the image as the one the person is looking at, which the app opens on next time. */
export async function showImage(name: string): Promise<void> {
  await call("show_image", { name });
}

/** The image, with its file or the version `version` kept for it frame by frame, and how long each frame shows. */
export async function viewImage(
  name: string,
  version: string | null,
): Promise<ImageView> {
  return (await structuredFrom(
    "view_image",
    version === null ? { name } : { name, version },
  )) as ImageView;
}

/**
 * Rename the image, or move it to another folder of the directory. With `numbered`, a name that is taken becomes the
 * next free one like it, which the image returned has.
 */
export async function moveImage(
  name: string,
  newName: string,
  numbered = false,
): Promise<ImageSummary> {
  return (await structuredFrom("move_image", {
    name,
    new_name: newName,
    numbered,
  })) as ImageSummary;
}

/** Make another image with a copy of the image's file and of everything kept for it. */
export async function copyImage(
  name: string,
  newName: string,
  numbered = false,
): Promise<ImageSummary> {
  return (await structuredFrom("copy_image", {
    name,
    new_name: newName,
    numbered,
  })) as ImageSummary;
}

/**
 * Bring a file sent up under `upload` into the directory as a new image, in `folder` or at the top when null, under
 * the file's own name.
 */
export async function importImage(
  upload: string,
  folder: string | null,
  numbered = false,
): Promise<ImageSummary> {
  return (await structuredFrom(
    "import_image",
    folder === null ? { upload, numbered } : { upload, folder, numbered },
    START_TIMEOUT_MS,
  )) as ImageSummary;
}

/**
 * Ask the person for image files in their platform's file dialog, and bring each into `folder`, or the top when
 * null.
 */
export async function chooseImageFiles(
  folder: string | null,
): Promise<ImageImports> {
  return (await structuredFrom(
    "choose_image_files",
    folder === null ? {} : { folder },
    DIALOG_TIMEOUT_MS,
  )) as ImageImports;
}

/**
 * Ask the person for a folder in their platform's folder dialog, and bring it into `folder`, or the top when null,
 * with the folders in it and the images among its files.
 */
export async function chooseImageFolder(
  folder: string | null,
): Promise<ImageImports> {
  return (await structuredFrom(
    "choose_image_folder",
    folder === null ? {} : { folder },
    DIALOG_TIMEOUT_MS,
  )) as ImageImports;
}

/** Make a folder in the directory, and return its name. */
export async function createFolder(
  name: string,
  numbered = false,
): Promise<string> {
  const structured = await structuredFrom("create_folder", {
    name,
    numbered,
  });
  return structured.name as string;
}

/** Rename a folder, or move it into another, with everything in it, and return its name. */
export async function moveFolder(
  name: string,
  newName: string,
  numbered = false,
): Promise<string> {
  const structured = await structuredFrom("move_folder", {
    name,
    new_name: newName,
    numbered,
  });
  return structured.name as string;
}

/**
 * Delete every image in a folder, then the folder. Returns the files in it that are not images, which are left with
 * the folder.
 */
export async function deleteFolder(name: string): Promise<string[]> {
  const structured = await structuredFrom(
    "delete_folder",
    { name },
    START_TIMEOUT_MS,
  );
  return structured.left as string[];
}

/** Keep an image that has no file under the name of the file that is likely its own. */
export async function relinkImage(name: string): Promise<void> {
  await call("relink_image", { name });
}

/** Delete the image's file and everything kept for it. */
export async function deleteImage(name: string): Promise<void> {
  await call("delete_image", { name }, DELETE_TIMEOUT_MS);
}

/** Put an earlier version of the image back in its file. */
export async function restoreImageVersion(
  name: string,
  version: string,
): Promise<ImageSummary> {
  return (await structuredFrom("restore_image_version", {
    name,
    version,
  })) as ImageSummary;
}

/** What happened to the image, run by run; only what is new since `after`, the cursor of an earlier read. */
export async function readImageActivity(
  name: string,
  after: string | null,
): Promise<ImageActivity> {
  return (await structuredFrom(
    "read_image_activity",
    after === null ? { name } : { name, after },
  )) as ImageActivity;
}

/**
 * Show an image or a folder of the directory in the platform's file manager: a folder opened, and an image selected in
 * its folder. Null shows the directory.
 */
export async function showInFileManager(name: string | null): Promise<void> {
  await call("show_in_file_manager", name === null ? {} : { name });
}

/**
 * An image as a data URL: its file, or the version `version` kept for it; with `small`, a thumbnail of either. The
 * view's content security policy lets it load images from nowhere else.
 */
export function readImagePicture(
  name: string,
  version: string | null,
  small: boolean,
): Promise<string> {
  if (small) {
    return readImage(IMAGE_THUMBNAIL_PREFIX, `${version ?? FILE}/${name}`);
  }
  return version === null
    ? readImage(IMAGE_FILE_PREFIX, name)
    : readImage(IMAGE_VERSION_PREFIX, `${version}/${name}`);
}

/** One frame of the image's file, or of the version `version` kept for it, as a data URL; with `small`, a thumbnail. */
export function readImageFrame(
  name: string,
  version: string | null,
  frame: number,
  small: boolean,
): Promise<string> {
  return readImage(
    small ? FRAME_THUMBNAIL_PREFIX : IMAGE_FRAME_PREFIX,
    `${version ?? FILE}/${frame}/${name}`,
  );
}

/** An in-progress image of a run on the image, by the index its `preview` event has, as a data URL. */
export function readRunPreview(
  name: string,
  run: string,
  index: number,
): Promise<string> {
  return readImage(RUN_PREVIEW_PREFIX, `${run}/${index}/${name}`);
}

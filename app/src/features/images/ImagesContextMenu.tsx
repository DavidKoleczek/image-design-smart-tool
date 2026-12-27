import { restoreImageVersion, showInFileManager } from "@/api/images";
import type { ImageSummary } from "@/api/types";
import { Icon } from "@/components/ui/icon";
import { MenuItem, MenuSeparator } from "@/components/ui/menu";
import type { Explorer as ExplorerModel } from "@/features/images/explorer/useExplorer";
import { ReferenceItems } from "@/features/images/ImageMenu";
import {
  fileGone,
  fileManager,
  pathIn,
  shortDirectory,
} from "@/features/images/lib/images";
import { reportFailure, type Chosen } from "@/features/images/lib/organize";
import type { Entry } from "@/features/images/lib/tree";
import { describe } from "@/lib/errors";
import { baseName } from "@/lib/paths";
import { copyText } from "@/lib/utils";

function OrganizingItems({
  explorer,
  path,
}: {
  explorer: ExplorerModel;
  path: string;
}) {
  const allowed = explorer.renames(path);
  return (
    <>
      <MenuItem disabled={!allowed} onClick={() => explorer.clip(true)}>
        <Icon name="cut" />
        Cut
      </MenuItem>
      <MenuItem disabled={!allowed} onClick={() => explorer.clip(false)}>
        <Icon name="copy" />
        Copy
      </MenuItem>
    </>
  );
}

function RenameItem({
  explorer,
  path,
}: {
  explorer: ExplorerModel;
  path: string;
}) {
  return (
    <MenuItem
      disabled={!explorer.renames(path)}
      onClick={() => explorer.rename(path)}
    >
      <Icon name="rename" />
      Rename
    </MenuItem>
  );
}

function NewFolderItem({
  explorer,
  path,
}: {
  explorer: ExplorerModel;
  path: string;
}) {
  return (
    <MenuItem onClick={() => explorer.newFolder(path)}>
      <Icon name="folder-add" />
      New folder
    </MenuItem>
  );
}

function AddItems({
  explorer,
  path,
  onAdd,
}: {
  explorer: ExplorerModel;
  path: string;
  onAdd: (chosen: Chosen, folder: string) => void;
}) {
  return (
    <>
      <MenuItem onClick={() => onAdd("images", path)}>
        <Icon name="import" />
        Add images
      </MenuItem>
      <MenuItem onClick={() => onAdd("folder", path)}>
        <Icon name="folder" />
        Add a folder
      </MenuItem>
      <MenuItem
        disabled={!explorer.pastes}
        onClick={() => explorer.paste(path)}
      >
        <Icon name="paste" />
        Paste
      </MenuItem>
    </>
  );
}

// Where an entry is on this machine: its full path to copy, and the file manager to show it in. "" is the directory.
function LocateItems({
  directory,
  paths,
}: {
  directory: string | undefined;
  paths: string[];
}) {
  if (directory === undefined) {
    return null;
  }
  const full = paths.map((path) =>
    path ? pathIn(directory, path) : directory,
  );
  const [only] = paths.length === 1 ? paths : [];
  return (
    <>
      <MenuSeparator />
      <MenuItem
        onClick={() =>
          void copyText(full.join("\n")).then(
            (copied) =>
              copied ||
              reportFailure(
                full.length === 1
                  ? "The path was not copied."
                  : "The paths were not copied.",
                "The app could not write to the clipboard.",
              ),
          )
        }
      >
        <Icon name="copy" />
        Copy as path
      </MenuItem>
      {only !== undefined && (
        <MenuItem
          onClick={() =>
            void showInFileManager(only || null).catch((cause: unknown) =>
              reportFailure(
                `${only ? baseName(only) : shortDirectory(directory)} was not shown in ${fileManager(directory)}.`,
                describe(cause),
              ),
            )
          }
        >
          <Icon name="folder" />
          Open in {fileManager(directory)}
        </MenuItem>
      )}
    </>
  );
}

function DeleteItem({ onDelete }: { onDelete: () => void }) {
  return (
    <>
      <MenuSeparator />
      <MenuItem onClick={onDelete} className="text-danger">
        <Icon name="delete" />
        Delete
      </MenuItem>
    </>
  );
}

/** Context menu items for the root space, multi-selection, folder, missing-file image, or image entry. */
export function ImagesContextMenu({
  entry,
  explorer,
  images,
  directory,
  source,
  onNew,
  onOpenTab,
  onUseInNew,
  onAddReference,
  onAdd,
  onAsk,
}: {
  entry: Entry | null;
  explorer: ExplorerModel;
  images: ReadonlyMap<string, ImageSummary>;
  directory: string | undefined;
  source: string | null;
  onNew: (folder?: string) => void;
  onOpenTab: (name: string) => void;
  onUseInNew: (name: string) => void;
  onAddReference: (name: string) => void;
  onAdd: (chosen: Chosen, folder: string) => void;
  onAsk: (asked: Promise<unknown>, otherwise: string) => void;
}) {
  if (entry === null) {
    return (
      <>
        <MenuItem onClick={() => onNew("")}>
          <Icon name="add" />
          New image
        </MenuItem>
        <NewFolderItem explorer={explorer} path="" />
        <AddItems explorer={explorer} path="" onAdd={onAdd} />
        <LocateItems directory={directory} paths={[""]} />
      </>
    );
  }
  const { path } = entry;
  const picked = [...explorer.selection.paths];
  if (picked.length > 1) {
    // Only what can go into a request: an image with a file, other than the one the request edits.
    const referable = picked.filter((each) => {
      const image = images.get(each);
      return image !== undefined && image.sha256 !== null && each !== source;
    });
    return (
      <>
        <MenuItem
          disabled={referable.length === 0}
          onClick={() => referable.forEach(onAddReference)}
        >
          <Icon name="attach" />
          Add as references
        </MenuItem>
        <MenuSeparator />
        <OrganizingItems explorer={explorer} path={path} />
        <LocateItems directory={directory} paths={picked} />
        <DeleteItem onDelete={explorer.remove} />
      </>
    );
  }
  if (entry.folder) {
    return (
      <>
        <MenuItem onClick={() => onNew(path)}>
          <Icon name="add" />
          New image
        </MenuItem>
        <NewFolderItem explorer={explorer} path={path} />
        <AddItems explorer={explorer} path={path} onAdd={onAdd} />
        <MenuSeparator />
        <OrganizingItems explorer={explorer} path={path} />
        <RenameItem explorer={explorer} path={path} />
        <LocateItems directory={directory} paths={[path]} />
        <DeleteItem onDelete={explorer.remove} />
      </>
    );
  }
  const image = images.get(path);
  const last = image?.versions.at(-1);
  if (image && last && fileGone(image)) {
    return (
      <>
        <MenuItem
          onClick={() =>
            onAsk(
              restoreImageVersion(path, last.id),
              `${baseName(path)} was not put back.`,
            )
          }
        >
          <Icon name="undo" />
          Put its last version back
        </MenuItem>
        <DeleteItem onDelete={explorer.remove} />
      </>
    );
  }
  return (
    <>
      <MenuItem onClick={() => onOpenTab(path)}>
        <Icon name="link-out" />
        Open in a new tab
      </MenuItem>
      <MenuSeparator />
      <ReferenceItems
        name={path}
        source={source}
        onUseInNew={onUseInNew}
        onAddReference={onAddReference}
      />
      <MenuSeparator />
      <OrganizingItems explorer={explorer} path={path} />
      <RenameItem explorer={explorer} path={path} />
      <NewFolderItem explorer={explorer} path={path} />
      <LocateItems directory={directory} paths={[path]} />
      <DeleteItem onDelete={explorer.remove} />
    </>
  );
}

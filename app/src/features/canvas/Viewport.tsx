import { useCallback, useRef, useState } from "react";

import type { ImageSummary, ImageVersion } from "@/api/types";
import { LoadingMark } from "@/components/ui/loading-mark";
import { Notice } from "@/components/ui/notice";
import { ProgressBar } from "@/components/ui/progress-bar";
import {
  closeNote,
  maskCanvas,
  removeMark,
  selectMark,
  setTool,
  updateMark,
  useCanvas,
  useGuides,
  type CanvasMode,
} from "@/features/canvas/lib/canvas";
import { markBox, type Mark } from "@/features/canvas/lib/marks";
import { MarkNote } from "@/features/canvas/MarkNote";
import { MarkOverlay } from "@/features/canvas/MarkOverlay";
import { MarkList } from "@/features/canvas/Marks";
import { Ruler } from "@/features/canvas/Ruler";
import { useViewportInteraction } from "@/features/canvas/useViewportInteraction";
import {
  RULER,
  useViewportTransform,
  ZOOM,
} from "@/features/canvas/useViewportTransform";
import {
  MarkedFrameBanner,
  MarkupBar,
  MaskBar,
  ZoomBar,
} from "@/features/canvas/ViewportControls";
import {
  framePicture,
  usePicture,
  versionPicture,
  type Picture,
} from "@/features/images/lib/pictures";
import type { Shown } from "@/features/images/lib/viewed";
import { dimensions } from "@/lib/format";
import { useShortcuts } from "@/lib/shortcuts";
import { cn } from "@/lib/utils";

const LABEL = 22;
// From here up a pixel is drawn as a square, so pixel art and single pixels can be read. A drawing has none.
const PIXELATED_FROM = 3;
// The frame an image being made shows in until the size it comes out at is known.
const UNKNOWN_SIZE = 1024;

/**
 * The image in view between its rulers, over the checkerboard where it is transparent. It starts fitted; a wheel
 * zooms on the pointer and a drag moves it. Compare shows the version before in its place. While a run works on
 * the image, what the image's file holds gives way to the run's latest in-progress image. In a mode, the marks or
 * the mask that guide the next request are drawn over it with the tool picked, and each mark drawn opens its note, to
 * write what should change there. An animation shows one frame at a time, and its marks only on the frame they were
 * drawn on.
 */
export function Viewport({
  image,
  shown,
  before,
  live,
  mode,
  animation,
}: {
  image: ImageSummary;
  shown: Shown;
  before: ImageVersion | null;
  /**
   * While a run works on the image: its latest in-progress image, the size it was asked for, if any, and whether marks
   * can be drawn over it to steer the run.
   */
  live: {
    preview: Picture | null;
    size: [number, number] | null;
    steering: boolean;
  } | null;
  /** What is drawn over the image to guide a request; null when it can take neither marks nor a mask. */
  mode: CanvasMode | null;
  /**
   * For an animation: the frame that shows, whether it plays, and the frame the marks for the next request are on,
   * if it has any.
   */
  animation: { frame: number; playing: boolean; marked: number | null } | null;
}) {
  const [compare, setCompare] = useState(false);
  const stage = useRef<HTMLDivElement>(null);
  const { tool, color, numbered, brush } = useCanvas();
  const guides = useGuides(image.name, shown.picture?.key ?? null);

  const compared = compare ? before : null;
  // What the run makes lands in the image's file, so it forms where that shows, and not over another version.
  const forming = live !== null && shown.file && compared === null;
  const preview = forming ? live.preview : null;
  // Of an animation, the frame in turn. The version before shows its own frame at that place, or its last.
  const frameOf = (of: Picture, frames: number) =>
    animation && frames > 1
      ? framePicture(of, Math.min(animation.frame, frames - 1))
      : of;
  const picture = compared
    ? frameOf(versionPicture(image, compared), compared.frames)
    : (preview ?? (shown.picture && frameOf(shown.picture, shown.frames)));
  // The marks sit on one frame of an animation, so they show and are drawn only there, and not while it plays.
  const elsewhere =
    animation !== null &&
    animation.marked !== null &&
    (animation.playing || animation.frame !== animation.marked)
      ? animation.marked
      : null;
  // An image with no file yet takes the size the run was asked for.
  const blank = forming && shown.width === null;
  const width =
    (compared ?? shown).width ?? (blank ? (live.size?.[0] ?? UNKNOWN_SIZE) : 0);
  const height =
    (compared ?? shown).height ??
    (blank ? (live.size?.[1] ?? UNKNOWN_SIZE) : 0);
  const id = compared ? compared.id : (shown.version?.id ?? null);
  const { url, error } = usePicture(picture);
  const vector = image.name.toLowerCase().endsWith(".svg");
  // Marks and the mask are drawn on what the next request edits, so not on the version before or an image forming,
  // except the marks of a message to the agent drawing it, which go on its latest render.
  const guiding =
    mode !== null &&
    url !== null &&
    compared === null &&
    elsewhere === null &&
    (live === null || live.steering)
      ? mode
      : null;
  const marks = guiding === "markup" ? guides.marks : [];
  const selected = marks.find((mark) => mark.id === guides.selected) ?? null;
  const selectedBox = selected ? markBox(selected) : null;
  const active =
    guiding === "markup"
      ? tool === "brush" || tool === "eraser"
        ? "select"
        : tool
      : guiding === "mask"
        ? tool === "brush" || tool === "eraser"
          ? tool
          : "pan"
        : "pan";

  const {
    host,
    hostElement,
    box,
    view,
    setView,
    zoom,
    left,
    top,
    zoomBy,
    fitIt,
    focusBox,
  } = useViewportTransform({
    width,
    height,
    hasFile: shown.width !== null,
  });

  const {
    panning,
    draft,
    cursor,
    drawing,
    painting,
    onPointerDown,
    onPointerMove,
    endDrag,
    onPointerLeave,
    startMove,
    startResize,
  } = useViewportInteraction({
    name: image.name,
    width,
    height,
    mode,
    guiding,
    tool,
    active,
    color,
    brush,
    marks,
    selected,
    selectedBox,
    animation,
    view,
    setView,
    hostElement,
    stage,
  });

  const toggleCompare = () => before && setCompare((on) => !on);
  const deleteSelected = () => selected && removeMark(image.name, selected.id);

  useShortcuts({
    f: fitIt,
    c: toggleCompare,
    "+": () => zoomBy(ZOOM.button),
    "=": () => zoomBy(ZOOM.button),
    "-": () => zoomBy(1 / ZOOM.button),
    delete: deleteSelected,
    backspace: deleteSelected,
    escape: () => selectMark(image.name, null),
  });

  /** Pick a mark from the list, and bring it into view when the canvas is zoomed past it. */
  const showMark = (mark: Mark) => {
    selectMark(image.name, mark.id);
    setTool("select");
    focusBox(markBox(mark));
  };

  const maskHost = useCallback(
    (element: HTMLDivElement | null) => {
      if (!element) {
        return;
      }
      const canvas = maskCanvas(image.name, width, height);
      canvas.className = "block size-full";
      element.appendChild(canvas);
      return () => canvas.remove();
    },
    [image.name, width, height],
  );

  // A name whose only runs made nothing is not a failure of its own: how the last run ended is said elsewhere.
  const unmade =
    picture === null &&
    live === null &&
    image.versions.length === 0 &&
    (image.last_run !== null || (image.design ?? null) !== null);
  const missing =
    picture !== null || live !== null || unmade
      ? null
      : image.versions.length > 0
        ? "This image's file is gone or can't be read. Pick a version below and restore it."
        : "This file is not an image the app can show.";

  return (
    <div
      ref={host}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onPointerLeave={onPointerLeave}
      // A press of the wheel would otherwise start the browser's own scrolling, and one beside an open note, as on its
      // mark or a color, would take the focus out of the note.
      onMouseDown={(event) =>
        (event.button === 1 || guides.noting) && event.preventDefault()
      }
      className={cn(
        "relative min-h-0 min-w-0 flex-1 touch-none overflow-hidden bg-canvas select-none",
        width > 0 &&
          (panning
            ? "cursor-grabbing"
            : active === "pan"
              ? "cursor-grab"
              : "cursor-default"),
      )}
    >
      <div
        aria-hidden
        className="absolute top-0 left-0 z-30 size-5 border-r border-b border-line bg-panel"
      />
      {live && <ProgressBar className="top-5 right-0 left-5 z-20" />}
      <Ruler
        horizontal
        origin={left}
        zoom={zoom}
        length={box.width}
        extent={width}
      />
      <Ruler
        horizontal={false}
        origin={top}
        zoom={zoom}
        length={box.height}
        extent={height}
      />
      {width > 0 && (
        <>
          <div
            style={{
              left,
              top: top - LABEL,
              width: Math.max(width * zoom, 220),
            }}
            className="pointer-events-none absolute flex items-baseline gap-2 whitespace-nowrap text-ink-muted"
          >
            <span className="text-caption font-medium text-ink">
              {image.name}
            </span>
            <span className="mono-annotation">
              {id && `${id}  `}
              {dimensions(width, height)}
            </span>
            {compared && (
              <span className="bg-accent px-1.5 mono-annotation text-on-accent">
                before, {compared.id}
              </span>
            )}
            {preview && (
              <span className="bg-accent px-1.5 mono-annotation text-on-accent">
                in progress
              </span>
            )}
          </div>
          <div
            ref={stage}
            style={{ left, top, width: width * zoom, height: height * zoom }}
            className={cn(
              "absolute grid place-items-center outline outline-line",
              url ? "checker" : "bg-panel",
              drawing && "cursor-crosshair",
              painting && "cursor-none",
            )}
          >
            {url ? (
              <img
                src={url}
                alt={id ? `${image.name} ${id}` : image.name}
                draggable={false}
                className={cn(
                  "pointer-events-none absolute inset-0 block size-full",
                  // An in-progress image can come at another size than the image it will replace.
                  preview && "object-contain",
                  zoom >= PIXELATED_FROM &&
                    !vector &&
                    "[image-rendering:pixelated]",
                )}
              />
            ) : (
              !error && (
                <span className="flex flex-col items-center gap-2 text-title">
                  <LoadingMark size={24} />
                  {blank && "Generating your image"}
                </span>
              )
            )}
            {guiding === "mask" && (
              <div
                ref={maskHost}
                className="pointer-events-none absolute inset-0 opacity-55"
              />
            )}
            {guiding === "markup" && (
              <MarkOverlay
                marks={marks}
                draft={draft}
                selected={selected}
                selectedBox={selectedBox}
                numbered={numbered}
                noting={guides.noting}
                selectable={active === "select"}
                width={width}
                height={height}
                zoom={zoom}
                room={box.width - left}
                onMoveMark={startMove}
                onResizeMark={startResize}
              />
            )}
          </div>
        </>
      )}
      {(missing ?? error) && (
        <Notice className="absolute top-8 right-3 left-8 z-10 mr-44 cursor-default">
          {missing ?? `Could not read the image. ${error}`}
        </Notice>
      )}
      {unmade && (
        <Notice
          tone="neutral"
          icon="image"
          className="absolute top-8 right-3 left-8 z-10 mr-44 cursor-default"
        >
          No image has been made for this name yet. Generate again, or delete
          it.
        </Notice>
      )}
      {painting && cursor && (
        <span
          aria-hidden
          style={{
            left: cursor.x,
            top: cursor.y,
            width: brush * zoom,
            height: brush * zoom,
          }}
          className="ring-white/70 pointer-events-none absolute z-20 -translate-1/2 rounded-full border border-ink ring-1"
        />
      )}
      {guiding === "markup" && (
        <MarkupBar
          imageName={image.name}
          color={color}
          numbered={numbered}
          marksCount={marks.length}
          selected={selected}
          noting={guides.noting}
          onDeleteSelected={deleteSelected}
        />
      )}
      {elsewhere !== null && (
        <MarkedFrameBanner imageName={image.name} frame={elsewhere} />
      )}
      {guiding === "mask" && (
        <MaskBar
          imageName={image.name}
          brush={brush}
          painted={guides.painted}
        />
      )}
      {selected && selectedBox && guides.noting && (
        <MarkNote
          key={selected.id}
          mark={selected}
          place={{
            x: left + selectedBox.x * width * zoom,
            y: top + selectedBox.y * height * zoom,
            w: selectedBox.w * width * zoom,
            h: selectedBox.h * height * zoom,
          }}
          room={box}
          edge={RULER}
          onChange={(note) =>
            updateMark(image.name, selected.id, (mark) => ({ ...mark, note }))
          }
          onDone={() => closeNote(image.name)}
          onDelete={deleteSelected}
        />
      )}
      {guiding === "markup" && url && marks.length > 0 && (
        <MarkList
          marks={marks}
          selected={guides.selected}
          url={url}
          width={width}
          height={height}
          onShow={showMark}
          onDelete={(mark) => removeMark(image.name, mark.id)}
        />
      )}
      <ZoomBar
        zoom={zoom}
        before={before}
        compared={compared}
        onZoomIn={() => zoomBy(ZOOM.button)}
        onZoomOut={() => zoomBy(1 / ZOOM.button)}
        onFit={fitIt}
        onToggleCompare={toggleCompare}
      />
    </div>
  );
}

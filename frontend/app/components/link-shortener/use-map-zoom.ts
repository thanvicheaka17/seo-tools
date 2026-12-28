import { useEffect, useRef, useState, type PointerEvent } from "react";

const MAX_SCALE = 12;
const DRAG_THRESHOLD = 4; // pixels, so a slightly shaky click isn't a drag

/** The visible part of the map: its top left corner, and how far it is zoomed in. */
interface View {
  x: number;
  y: number;
  scale: number;
}

const WHOLE_MAP: View = { x: 0, y: 0, scale: 1 };

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

/**
 * Zooming and moving for an SVG map of `width` by `height`.
 * Spread `handlers` on the element around the map and give it `ref`.
 */
export function useMapZoom(width: number, height: number) {
  const ref = useRef<HTMLDivElement>(null);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const dragStart = useRef<{ x: number; y: number } | null>(null);
  const [view, setView] = useState(WHOLE_MAP);

  /** Keeps the view inside the map. */
  function fit({ x, y, scale }: View): View {
    return {
      x: clamp(x, 0, width - width / scale),
      y: clamp(y, 0, height - height / scale),
      scale,
    };
  }

  /** Zooms while the point at `at` (0 to 1 across and down the element) stays where it is. */
  function zoom(factor: number, at = { x: 0.5, y: 0.5 }) {
    setView((old) => {
      let scale = clamp(old.scale * factor, 1, MAX_SCALE);
      if (scale < 1.001) scale = 1; // rounding can leave it a hair above
      const change = 1 / old.scale - 1 / scale;
      return fit({ x: old.x + at.x * width * change, y: old.y + at.y * height * change, scale });
    });
  }

  /** Moves the map by a distance on screen. */
  function pan(dx: number, dy: number) {
    const box = ref.current?.getBoundingClientRect();
    if (!box) return;
    setView((old) =>
      fit({
        ...old,
        x: old.x - (dx / box.width) * (width / old.scale),
        y: old.y - (dy / box.height) * (height / old.scale),
      }),
    );
  }

  /** Moves a point of the map to the middle, unless it is already in view. */
  function reveal([x, y]: number[]) {
    setView((old) => {
      const [w, h] = [width / old.scale, height / old.scale];
      const visible = x >= old.x && x <= old.x + w && y >= old.y && y <= old.y + h;
      return visible ? old : fit({ ...old, x: x - w / 2, y: y - h / 2 });
    });
  }

  function fractionAt(x: number, y: number) {
    const box = ref.current?.getBoundingClientRect();
    return box ? { x: (x - box.left) / box.width, y: (y - box.top) / box.height } : undefined;
  }

  // React can't stop the page from scrolling too: its wheel listeners are passive.
  const onWheel = useRef<(event: WheelEvent) => void>(() => {});
  onWheel.current = (event) => {
    // Once the map can't zoom any further, the wheel scrolls the page again.
    const canZoom = event.deltaY < 0 ? view.scale < MAX_SCALE : view.scale > 1;
    if (!canZoom && !event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    const pixels = event.deltaMode === WheelEvent.DOM_DELTA_LINE ? event.deltaY * 30 : event.deltaY;
    zoom(Math.exp(-clamp(pixels, -100, 100) / 250), fractionAt(event.clientX, event.clientY));
  };
  useEffect(() => {
    const element = ref.current;
    const listener = (event: WheelEvent) => onWheel.current(event);
    element?.addEventListener("wheel", listener, { passive: false });
    return () => element?.removeEventListener("wheel", listener);
  }, []);

  function onPointerDown(event: PointerEvent) {
    if (event.button !== 0) return;
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
    dragStart.current = { x: event.clientX, y: event.clientY };
  }

  function onPointerMove(event: PointerEvent) {
    const before = pointers.current.get(event.pointerId);
    if (!before) return;
    const now = { x: event.clientX, y: event.clientY };
    const other = [...pointers.current].find(([id]) => id !== event.pointerId)?.[1];

    if (!other && dragStart.current) {
      const moved = Math.hypot(now.x - dragStart.current.x, now.y - dragStart.current.y);
      if (moved < DRAG_THRESHOLD) return;
      dragStart.current = null;
    }
    ref.current?.setPointerCapture(event.pointerId);
    pointers.current.set(event.pointerId, now);

    if (other) {
      // Two fingers: the point between them moves half as far as the finger that moved.
      const distance = (point: typeof now) => Math.hypot(point.x - other.x, point.y - other.y);
      pan((now.x - before.x) / 2, (now.y - before.y) / 2);
      zoom(
        distance(now) / Math.max(1, distance(before)),
        fractionAt((now.x + other.x) / 2, (now.y + other.y) / 2),
      );
    } else {
      pan(now.x - before.x, now.y - before.y);
    }
  }

  function onPointerEnd(event: PointerEvent) {
    pointers.current.delete(event.pointerId);
  }

  return {
    ref,
    view,
    zoom,
    reveal,
    reset: () => setView(WHOLE_MAP),
    canZoomIn: view.scale < MAX_SCALE,
    canZoomOut: view.scale > 1,
    viewBox: `${view.x} ${view.y} ${width / view.scale} ${height / view.scale}`,
    /** Where a point of the map is on screen, from 0 to 1; outside that it is out of view. */
    toScreen: ([x, y]: number[]) => ({
      x: ((x - view.x) / width) * view.scale,
      y: ((y - view.y) / height) * view.scale,
    }),
    handlers: {
      onPointerDown,
      onPointerMove,
      onPointerUp: onPointerEnd,
      onPointerCancel: onPointerEnd,
      onPointerLeave: onPointerEnd,
      onDoubleClick: (event: React.MouseEvent) =>
        zoom(2, fractionAt(event.clientX, event.clientY)),
    },
  };
}

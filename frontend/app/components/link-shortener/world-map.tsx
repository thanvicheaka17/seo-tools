import { useState, type FocusEvent, type ReactNode } from "react";
import worldMap from "~/lib/world-map.json";
import type { Counts } from "~/lib/types";
import { Button } from "../ui/button";
import { Card } from "../ui/card";
import { useMapZoom } from "./use-map-zoom";

/**
 * Outlines from Natural Earth (public domain), by ISO country code. Countries too small to
 * see at this size have no `path` and are drawn as a dot at their `center`. Each country has
 * its own `color`, the same on every link and unlike its neighbors.
 */
const COUNTRIES: Record<string, { path?: string; center: number[]; color: string }> = worldMap.countries;
const { width: WIDTH, height: HEIGHT } = worldMap;

/** A place on the visible part of the map, from 0 to 1 across and down. */
interface Point {
  x: number;
  y: number;
}

function clicksText(count: number) {
  return `${count.toLocaleString()} ${count === 1 ? "click" : "clicks"}`;
}

export function WorldMap({
  title,
  counts,
  formatName,
}: {
  title: string;
  counts: Counts;
  formatName: (code: string) => string;
}) {
  const [active, setActive] = useState<string | null>(null);
  const map = useMapZoom(WIDTH, HEIGHT);

  const placed = Object.entries(counts)
    .filter(([code]) => code in COUNTRIES)
    .sort(([, a], [, b]) => b - a);

  /** Shows the tooltip on hover, on tap and with the keyboard. */
  const activate = (code: string) => ({
    // Not onPointerEnter: that also fires when the map moves under a resting mouse.
    onPointerMove: () => setActive(code),
    onPointerDown: () => setActive(code),
    onPointerLeave: () => setActive((current) => (current === code ? null : current)),
    onFocus: (event: FocusEvent) => {
      setActive(code);
      if (event.target.matches(":focus-visible")) map.reveal(COUNTRIES[code].center);
    },
    onBlur: () => setActive(null),
  });
  const describe = (code: string, count: number) => ({
    role: "img",
    tabIndex: 0,
    "aria-label": `${formatName(code)}: ${clicksText(count)}`,
    ...activate(code),
  });

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div>
          <h2 className="text-sm font-semibold text-foreground">{title}</h2>
          <p className="mt-1 text-xs text-foreground-muted">
            {placed.length
              ? `${placed.length} ${placed.length === 1 ? "country" : "countries"}`
              : "No clicks with a known country yet"}
          </p>
        </div>
        <div className="flex gap-1.5">
          <Button
            size="sm"
            aria-label="Zoom out"
            title="Zoom out"
            disabled={!map.canZoomOut}
            onClick={() => map.zoom(1 / 1.6)}
          >
            −
          </Button>
          <Button
            size="sm"
            aria-label="Zoom in"
            title="Zoom in (or use the mouse wheel)"
            disabled={!map.canZoomIn}
            onClick={() => map.zoom(1.6)}
          >
            +
          </Button>
          <Button size="sm" disabled={!map.canZoomOut} onClick={map.reset}>
            Reset
          </Button>
        </div>
      </div>

      <div className="relative mx-auto max-w-4xl">
        <div
          ref={map.ref}
          {...map.handlers}
          className={`relative select-none overflow-clip rounded-md ${
            map.canZoomOut ? "cursor-grab touch-none active:cursor-grabbing" : "touch-pan-y"
          }`}
        >
          <svg viewBox={map.viewBox} className="block h-auto w-full">
            <g className="fill-surface-muted stroke-surface-raised" strokeWidth={0.5}>
              {Object.entries(COUNTRIES).map(
                ([code, { path }]) =>
                  path &&
                  !counts[code] && (
                    <path
                      key={code}
                      d={path}
                      vectorEffect="non-scaling-stroke"
                      {...activate(code)}
                    />
                  ),
              )}
            </g>
            <g className="stroke-surface-raised" strokeWidth={0.5}>
              {placed.map(([code, count]) => {
                const { path, color } = COUNTRIES[code];
                return (
                  path && (
                    <path
                      key={code}
                      d={path}
                      fill={color}
                      vectorEffect="non-scaling-stroke"
                      className="outline-none hover:stroke-foreground hover:stroke-[1.5] focus-visible:stroke-foreground focus-visible:stroke-2"
                      {...describe(code, count)}
                    />
                  )
                );
              })}
            </g>
          </svg>

          {placed.map(([code, count]) => {
            const { path, center, color } = COUNTRIES[code];
            return (
              !path && (
                <span
                  key={code}
                  className="absolute h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full outline-none ring-2 ring-surface-raised after:absolute after:-inset-1.5 hover:ring-foreground focus-visible:ring-foreground"
                  style={{ ...percent(map.toScreen(center)), backgroundColor: color }}
                  {...describe(code, count)}
                />
              )
            );
          })}
        </div>

        {active && (
          <MapTooltip at={map.toScreen(COUNTRIES[active].center)}>
            <span className="font-medium">{formatName(active)}</span>:{" "}
            {counts[active] ? clicksText(counts[active]) : "no clicks"}
          </MapTooltip>
        )}
      </div>
    </Card>
  );
}

/** Above its point, or below it near the top. Stays on the map when the point is out of view. */
function MapTooltip({ at, children }: { at: Point; children: ReactNode }) {
  const x = Math.min(1, Math.max(0, at.x));
  const y = Math.min(1, Math.max(0, at.y));
  return (
    <div aria-hidden className="pointer-events-none absolute z-10" style={percent({ x, y })}>
      <div
        className={`absolute whitespace-nowrap rounded-md border border-border bg-surface-raised px-2 py-1 text-xs text-foreground shadow-sm ${
          y < 0.2 ? "top-3" : "bottom-3"
        } ${x < 0.5 ? "left-0" : "right-0"}`}
      >
        {children}
      </div>
    </div>
  );
}

function percent({ x, y }: Point) {
  return { left: `${x * 100}%`, top: `${y * 100}%` };
}

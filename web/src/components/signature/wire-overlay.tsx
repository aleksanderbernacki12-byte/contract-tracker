export function WireOverlay() {
  return (
    <svg aria-hidden="true" className="pointer-events-none absolute inset-0 z-[5] size-full overflow-visible">
      <path
        data-part="wire-path"
        pathLength={1}
        strokeDasharray={1}
        strokeDashoffset={1}
        strokeWidth={1.5}
        className="fill-none stroke-seal"
      />
      <circle data-part="wire-start" r={3.5} opacity={0} className="fill-seal" />
      <circle data-part="wire-end" r={3.5} opacity={0} className="fill-seal" />
    </svg>
  );
}

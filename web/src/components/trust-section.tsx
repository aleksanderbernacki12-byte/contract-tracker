import Link from "next/link";
import type { ReactNode, SVGProps } from "react";

const ILLUSTRATION_PROPS: SVGProps<SVGSVGElement> = {
  viewBox: "0 0 110 80",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.6,
  strokeLinecap: "round",
  className: "h-20 w-[110px] flex-none",
  "aria-hidden": true,
};

const LAYERS: readonly { title: string; text: string; illustration: ReactNode }[] = [
  {
    title: "AI reads every clause.",
    text: "And quotes the sentence each figure comes from.",
    illustration: (
      <svg {...ILLUSTRATION_PROPS}>
        <rect x="30" y="4" width="50" height="70" rx="2" />
        <line x1="38" y1="18" x2="72" y2="18" />
        <rect x="36" y="27" width="38" height="8" stroke="none" opacity={0.85} className="fill-highlight" />
        <line x1="38" y1="31" x2="72" y2="31" />
        <line x1="38" y1="44" x2="68" y2="44" />
        <line x1="38" y1="56" x2="60" y2="56" />
      </svg>
    ),
  },
  {
    title: "Software redoes the maths.",
    text: "Every date and amount, recomputed from the document.",
    illustration: (
      <svg {...ILLUSTRATION_PROPS}>
        <rect x="22" y="6" width="66" height="68" rx="6" />
        <line x1="22" y1="24" x2="88" y2="24" />
        <path d="M32 38 l5 5 l9 -10" className="stroke-highlight" />
        <line x1="54" y1="38" x2="78" y2="38" />
        <path d="M32 56 l5 5 l9 -10" />
        <line x1="54" y1="56" x2="74" y2="56" />
      </svg>
    ),
  },
  {
    title: "A person signs off.",
    text: "During the pilot, no answer leaves without review.",
    illustration: (
      <svg {...ILLUSTRATION_PROPS}>
        <rect x="43" y="2" width="24" height="20" rx="4" />
        <rect x="50" y="22" width="10" height="22" />
        <rect x="35" y="44" width="40" height="10" rx="3" />
        <circle cx="55" cy="68" r="10" className="stroke-highlight" />
      </svg>
    ),
  },
];

export function TrustSection() {
  return (
    <section aria-labelledby="trust-title" className="bg-seal text-paper">
      <div className="page-container grid gap-12 py-24 md:grid-cols-[1fr_1.2fr] md:gap-20 md:py-32">
        <div>
          <h2 id="trust-title" className="text-[clamp(36px,4.6vw,62px)] leading-[1.02]">
            AI proposes. Software verifies. <em className="text-highlight">A person approves.</em>
          </h2>
          <p className="mb-8 mt-5 text-lg text-paper/75">When a document is unclear, we say so instead of guessing.</p>
          <Link
            href="/security"
            className="text-[15px] font-medium underline decoration-highlight decoration-[3px] underline-offset-[6px] hover:decoration-paper"
          >
            How we handle your documents →
          </Link>
        </div>
        <ol>
          {LAYERS.map((layer) => (
            <li key={layer.title} className="flex items-center gap-6 border-t border-paper/20 py-[22px]">
              {layer.illustration}
              <div>
                <h3 className="text-2xl">{layer.title}</h3>
                <p className="mt-0.5 text-[15px] text-paper/70">{layer.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

import Link from "next/link";

export function SiteLogo() {
  return (
    <Link href="/" className="flex items-center gap-2.5 font-serif text-[23px] tracking-tight">
      <span aria-hidden="true" className="grid size-5 place-items-center rounded-full border-2 border-seal">
        <span className="size-2 rounded-full bg-seal" />
      </span>
      Forwardly
    </Link>
  );
}

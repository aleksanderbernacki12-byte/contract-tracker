import { SiteLogo } from "@/components/site-logo";
import { SiteNavigation } from "@/components/site-navigation";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 h-[72px] border-b border-line/60 bg-paper/95">
      <div className="page-container relative flex h-full items-center justify-between">
        <SiteLogo />
        <SiteNavigation />
      </div>
    </header>
  );
}

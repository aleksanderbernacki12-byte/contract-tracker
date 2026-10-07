export function PhotoBand() {
  return (
    <section
      aria-labelledby="photo-band-title"
      className="flex h-[480px] items-end bg-linear-to-br from-[#3a3c42] to-[#17191e] text-paper"
    >
      <div className="page-container w-full pb-16">
        <h2 id="photo-band-title" className="max-w-[9.5em] text-[clamp(36px,4.6vw,60px)] leading-[1.02]">
          For the people who read <em className="text-highlight">the fine print</em> so no one else has to.
        </h2>
      </div>
    </section>
  );
}

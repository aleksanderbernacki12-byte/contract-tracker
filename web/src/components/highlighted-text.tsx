export function HighlightedText({ text, phrase }: { text: string; phrase?: string }) {
  const start = phrase ? text.indexOf(phrase) : -1;
  if (!phrase || start === -1) return <>{text}</>;
  return (
    <>
      {text.slice(0, start)}
      <span className="marker">{phrase}</span>
      {text.slice(start + phrase.length)}
    </>
  );
}

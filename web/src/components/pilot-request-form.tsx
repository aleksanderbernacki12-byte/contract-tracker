const inputClass =
  "w-full rounded-lg border border-line bg-card px-3.5 py-3 text-[15px] text-ink focus:border-transparent focus:outline-2 focus:-outline-offset-1 focus:outline-forest";

const checkOptions = [
  { value: "contract-deadlines", label: "Contract deadlines" },
  { value: "invoice-check", label: "Invoice against contract" },
];

export function PilotRequestForm() {
  return (
    <form className="grid gap-4 text-left">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="grid gap-1.5 text-sm font-medium">
          Work email
          <input
            type="email"
            name="email"
            required
            autoComplete="email"
            placeholder="you@company.com"
            className={inputClass}
          />
        </label>
        <label className="grid gap-1.5 text-sm font-medium">
          Company
          <input
            type="text"
            name="company"
            required
            autoComplete="organization"
            placeholder="Company name"
            className={inputClass}
          />
        </label>
      </div>

      <fieldset className="grid gap-2">
        <legend className="mb-1.5 text-sm font-medium">What should we check?</legend>
        {checkOptions.map((option) => (
          <label key={option.value} className="flex items-center gap-2.5 text-[15px] text-ink-soft">
            <input
              type="checkbox"
              name="checks"
              value={option.value}
              defaultChecked
              className="size-4 accent-forest"
            />
            {option.label}
          </label>
        ))}
      </fieldset>

      <button
        type="submit"
        className="mt-1 cursor-pointer rounded-lg bg-forest px-[18px] py-3 text-[15px] font-semibold text-paper hover:bg-forest-dark"
      >
        Request a free check
      </button>
      <p className="text-[13px] text-ink-faint">
        No documents go through this form. We reply by email with the address to forward them to.
      </p>
    </form>
  );
}

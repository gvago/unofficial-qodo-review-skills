export function TextField({ id, label, value, onChange, error, type = "text", autoComplete }) {
  const errorId = `${id}-error`;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type={type}
        value={value}
        autoComplete={autoComplete}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        className={error ? "input input-error" : "input"}
        onChange={(event) => onChange(event.target.value)}
      />
      {error && <p id={errorId} className="field-error">{error}</p>}
    </div>
  );
}

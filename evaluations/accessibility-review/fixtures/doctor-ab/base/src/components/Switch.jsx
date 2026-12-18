export function Switch({ id, label, checked, onChange }) {
  return (
    <div className="switch-row">
      <button id={id} type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className="switch" />
      <label htmlFor={id}>{label}</label>
    </div>
  );
}

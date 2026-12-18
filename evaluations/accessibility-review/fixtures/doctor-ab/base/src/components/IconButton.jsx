export function IconButton({ icon, label, onClick }) {
  return (
    <button type="button" className="icon-button" aria-label={label} onClick={onClick}>
      <img src={icon} alt="" />
    </button>
  );
}

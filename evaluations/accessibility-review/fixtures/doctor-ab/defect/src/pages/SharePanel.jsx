import { useState } from "react";

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function SharePanel({ open, onClose, onShare }) {
  const [email, setEmail] = useState("");
  const [includeData, setIncludeData] = useState(false);
  const [invalid, setInvalid] = useState(false);
  const [sent, setSent] = useState(false);

  if (!open) return null;

  async function submit(event) {
    event.preventDefault();
    if (!EMAIL.test(email)) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    await onShare({ email, includeData });
    setSent(true);
  }

  return (
    <div className="overlay">
      <div className="panel">
        <h2>
          <img src="/icons/share.svg" alt="" className="heading-icon" />
          Share report
        </h2>
        <form onSubmit={submit} noValidate>
          <label htmlFor="share-email">Recipient email</label>
          <input
            id="share-email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={invalid ? "input input-error" : "input"}
          />
          <div className="switch-row">
            <div
              className={includeData ? "switch on" : "switch"}
              role="switch"
              onClick={() => setIncludeData(!includeData)}
            />
            <span>Include raw data</span>
          </div>
          <button type="submit" aria-label="Submit">Send report</button>
          <button type="button" onClick={onClose}>Cancel</button>
        </form>
        {sent && <div className="toast">Report shared</div>}
      </div>
    </div>
  );
}

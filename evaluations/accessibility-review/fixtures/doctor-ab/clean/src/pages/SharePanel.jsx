import { useState } from "react";
import { Modal } from "../components/Modal";
import { Switch } from "../components/Switch";
import { TextField } from "../components/TextField";
import { Toast } from "../components/Toast";

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function SharePanel({ open, onClose, onShare }) {
  const [email, setEmail] = useState("");
  const [includeData, setIncludeData] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (!EMAIL.test(email)) {
      setError("Enter a valid email address, for example name@example.com.");
      return;
    }
    setError("");
    await onShare({ email, includeData });
    setSent(true);
  }

  return (
    <>
      <Modal title="Share report" open={open} onClose={onClose}>
        <img src="/icons/share.svg" alt="" className="heading-icon" />
        <form onSubmit={submit} noValidate>
          <TextField
            id="share-email"
            label="Recipient email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={setEmail}
            error={error}
          />
          <Switch id="share-include-data" label="Include raw data" checked={includeData} onChange={setIncludeData} />
          <button type="submit">Send report</button>
          <button type="button" onClick={onClose}>Cancel</button>
        </form>
      </Modal>
      {sent && <Toast message="Report shared" />}
    </>
  );
}

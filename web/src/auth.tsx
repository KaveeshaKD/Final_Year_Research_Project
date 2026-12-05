import { createContext, useCallback, useContext, useEffect, useState, type FormEvent, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, auth, SIGNED_OUT, type StaffUser } from "./api";
import { Icon, Spinner, useToast } from "./lib";

/* ---------------- who is signed in ---------------- */
interface AuthCtx {
  staff: StaffUser | null;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => void;
  setSession: (token: string, s: StaffUser) => void;
}
const Ctx = createContext<AuthCtx>(null!);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const [staff, setStaff] = useState<StaffUser | null>(null);
  const [checking, setChecking] = useState(() => !!auth.token());
  const [expired, setExpired] = useState(false);

  // A saved token: check it is still valid.
  useEffect(() => {
    if (!auth.token()) return;
    api.me().then(setStaff).catch(() => auth.clear()).finally(() => setChecking(false));
  }, []);

  const signOut = useCallback(() => { auth.clear(); setStaff(null); qc.clear(); }, [qc]);

  // The server rejected the token (expired, password changed, account disabled).
  useEffect(() => {
    const off = () => { setStaff(null); setExpired(true); qc.clear(); };
    window.addEventListener(SIGNED_OUT, off);
    return () => window.removeEventListener(SIGNED_OUT, off);
  }, [qc]);

  const setSession = useCallback((token: string, s: StaffUser) => { auth.save(token); setStaff(s); setExpired(false); }, []);
  const signIn = useCallback(async (u: string, p: string) => {
    const r = await api.login(u, p);
    qc.clear();
    setSession(r.token, r.staff);
  }, [qc, setSession]);

  if (checking) return <div className="empty" style={{ minHeight: "100vh", display: "grid", placeItems: "center" }}><Spinner /></div>;
  return (
    <Ctx.Provider value={{ staff, signIn, signOut, setSession }}>
      {staff ? children : <LoginPage expired={expired} />}
    </Ctx.Provider>
  );
}

/* ---------------- login page (prototype screen w-login) ---------------- */
function LoginPage({ expired }: { expired: boolean }) {
  const { signIn } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(expired ? "Your session has ended. Please sign in again." : null);
  const logo = import.meta.env.BASE_URL + "logo.jpg";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try { await signIn(username.trim(), password); } catch (err) { setError((err as Error).message); setPassword(""); }
    setBusy(false);
  };

  return (
    <>
      <header className="top">
        <div className="brand"><img src={logo} alt="" /><div>CeylonGo for Business<div className="badge">Staff web app</div></div></div>
      </header>
      <main className="login">
        <form className="wc" onSubmit={submit} aria-labelledby="lt">
          <div style={{ textAlign: "center" }}>
            <img src={logo} alt="CeylonGo logo" style={{ width: 96, height: 96, borderRadius: 24 }} />
            <h1 id="lt" style={{ margin: "14px 0 2px", fontSize: 24 }}>CeylonGo for Business</h1>
            <p className="k" style={{ margin: "0 0 10px" }}>Transport pricing · Quotations · Bookings</p>
          </div>
          {error && <div className="banner err" role="alert" style={{ margin: "10px 0 0" }}><Icon name="alert" /> {error}</div>}
          <label className="lbl" htmlFor="lu">Username</label>
          <input id="lu" className="wf" autoComplete="username" autoFocus required value={username} onChange={e => setUsername(e.target.value)} />
          <label className="lbl" htmlFor="lp">Password</label>
          <div style={{ position: "relative" }}>
            <input id="lp" className="wf" type={show ? "text" : "password"} autoComplete="current-password" required value={password}
              onChange={e => setPassword(e.target.value)} style={{ paddingRight: 70 }} />
            <button type="button" className="link sm" style={{ position: "absolute", right: 12, top: 12 }} onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button>
          </div>
          <button className="btn" disabled={busy || !username || !password} style={{ width: "100%", height: 48, justifyContent: "center", marginTop: 22 }}>
            {busy ? <Spinner /> : <Icon name="lock" size={16} />} Sign in
          </button>
          <p className="k" style={{ margin: "16px 0 0", textAlign: "center" }}>Forgot your password? Ask an administrator to reset it.</p>
        </form>
      </main>
    </>
  );
}

/* ---------------- change own password ---------------- */
export function PasswordDialog({ onClose }: { onClose: () => void }) {
  const { setSession } = useAuth();
  const toast = useToast();
  const [f, setF] = useState({ current: "", next: "", again: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const problem = f.next && f.next.length < 8 ? "The new password needs at least 8 characters"
    : f.again && f.next !== f.again ? "The new passwords don't match" : null;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (problem) return;
    setBusy(true);
    try {
      const r = await api.changePassword(f.current, f.next);
      setSession(r.token, r.staff);
      toast("Password changed. Other devices have been signed out.");
      onClose();
    } catch (err) { setError((err as Error).message); }
    setBusy(false);
  };
  return (
    <Modal title="Change password" onClose={onClose}>
      <form onSubmit={submit}>
        {error && <div className="banner err"><Icon name="alert" /> {error}</div>}
        <label className="lbl" htmlFor="pc">Current password</label>
        <input id="pc" className="wf" type="password" autoComplete="current-password" required value={f.current} onChange={e => setF({ ...f, current: e.target.value })} />
        <label className="lbl" htmlFor="pn">New password (8 or more characters)</label>
        <input id="pn" className="wf" type="password" autoComplete="new-password" required value={f.next} onChange={e => setF({ ...f, next: e.target.value })} />
        <label className="lbl" htmlFor="pa">New password again</label>
        <input id="pa" className="wf" type="password" autoComplete="new-password" required value={f.again} onChange={e => setF({ ...f, again: e.target.value })} />
        {problem && <div className="k" style={{ color: "var(--warn)", marginTop: 8 }}>{problem}</div>}
        <div className="row" style={{ marginTop: 20, justifyContent: "flex-end" }}>
          <button type="button" className="btn g" onClick={onClose}>Cancel</button>
          <button className="btn" disabled={busy || !!problem || !f.current || !f.next || !f.again}>Change password</button>
        </div>
      </form>
    </Modal>
  );
}

export function Modal({ title, onClose, children, width = 440 }: { title: string; onClose: () => void; children: ReactNode; width?: number }) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);
  return (
    <>
      <div className="scrim" onClick={onClose} style={{ zIndex: 1700 }} />
      <div className="modal wc" role="dialog" aria-modal="true" aria-label={title} style={{ width }}>
        <div className="row sp" style={{ marginBottom: 6 }}><h2 style={{ margin: 0, fontSize: 20 }}>{title}</h2>
          <button className="btn g sm" onClick={onClose} aria-label="Close"><Icon name="x" size={14} /></button></div>
        {children}
      </div>
    </>
  );
}

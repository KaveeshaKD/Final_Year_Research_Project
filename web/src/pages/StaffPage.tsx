import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Role, type StaffUser } from "../api";
import { Modal, useAuth } from "../auth";
import { ErrorBanner, Icon, PageHead, Spinner, fmtDate, useToast } from "../lib";

/** Administrators: add staff, reset passwords, disable accounts. */
export default function StaffPage() {
  const { staff: me } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [resetFor, setResetFor] = useState<StaffUser | null>(null);
  const users = useQuery({ queryKey: ["staff-users"], queryFn: api.staffUsers, enabled: me?.role === "Admin" });
  const update = useMutation({
    mutationFn: ({ u, body }: { u: string; body: Parameters<typeof api.updateStaff>[1] }) => api.updateStaff(u, body),
    onSuccess: s => { qc.invalidateQueries({ queryKey: ["staff-users"] }); toast(`${s.full_name} updated`); },
    onError: e => toast((e as Error).message, true),
  });

  if (me?.role !== "Admin") return <><PageHead crumb="System" title="Staff accounts" /><div className="banner"><Icon name="lock" /> Only an administrator can manage staff accounts.</div></>;
  return (
    <>
      <PageHead crumb="System" title="Staff accounts">
        <button className="btn" onClick={() => setAdding(true)}><Icon name="plus" size={16} /> Add staff member</button>
      </PageHead>
      {users.isError && <ErrorBanner error={users.error} retry={() => users.refetch()} />}
      <div className="wc">
        {users.isPending ? <div className="empty"><Spinner /></div> : (
          <div className="tw"><table>
            <thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Last sign-in</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>{(users.data ?? []).map(u => {
              const self = u.username === me.username;
              return (
                <tr key={u.username} className={u.active ? "" : "off"}>
                  <td>{u.full_name}{self && <span className="k"> (you)</span>}</td>
                  <td>{u.username}</td>
                  <td>
                    <select className="wf" style={{ height: 34, width: 130 }} value={u.role} disabled={self}
                      onChange={e => update.mutate({ u: u.username, body: { role: e.target.value as Role } })}>
                      <option value="Staff">Staff</option><option value="Admin">Administrator</option>
                    </select>
                  </td>
                  <td>{u.last_login ? fmtDate(u.last_login) : <span className="k">never</span>}</td>
                  <td><span className="tag" style={u.active ? { background: "var(--ice)", color: "var(--deep)" } : {}}>{u.active ? "Active" : "Disabled"}</span></td>
                  <td><div className="row" style={{ gap: 6 }}>
                    <button className="btn sm g" onClick={() => setResetFor(u)}>Reset password</button>
                    {!self && <button className="btn sm g" onClick={() => update.mutate({ u: u.username, body: { active: !u.active } })}>{u.active ? "Disable" : "Enable"}</button>}
                  </div></td>
                </tr>
              );
            })}</tbody>
          </table></div>
        )}
        <div className="k" style={{ marginTop: 12 }}>Staff can price trips, save quotations and handle bookings. Administrators can also manage these accounts. Disabling an account or resetting its password signs that person out.</div>
      </div>
      {adding && <AddStaff onClose={() => setAdding(false)} />}
      {resetFor && <ResetPassword user={resetFor} onClose={() => setResetFor(null)} />}
    </>
  );
}

function AddStaff({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [f, setF] = useState({ full_name: "", username: "", role: "Staff" as Role, password: "" });
  const add = useMutation({
    mutationFn: () => api.addStaff(f),
    onSuccess: s => { qc.invalidateQueries({ queryKey: ["staff-users"] }); toast(`${s.full_name} can now sign in as ${s.username}`); onClose(); },
  });
  const submit = (e: FormEvent) => { e.preventDefault(); add.mutate(); };
  return (
    <Modal title="Add staff member" onClose={onClose}>
      <form onSubmit={submit}>
        {add.error && <ErrorBanner error={add.error} />}
        <label className="lbl" htmlFor="sn">Full name</label>
        <input id="sn" className="wf" required value={f.full_name} onChange={e => setF({ ...f, full_name: e.target.value })} />
        <div className="fg">
          <div><label className="lbl" htmlFor="su">Username</label>
            <input id="su" className="wf" required pattern="[A-Za-z0-9._\-]{3,60}" title="3 or more letters, numbers, dots, dashes or underscores"
              value={f.username} onChange={e => setF({ ...f, username: e.target.value })} /></div>
          <div><label className="lbl" htmlFor="sr">Role</label>
            <select id="sr" className="wf" value={f.role} onChange={e => setF({ ...f, role: e.target.value as Role })}>
              <option value="Staff">Staff</option><option value="Admin">Administrator</option></select></div>
        </div>
        <label className="lbl" htmlFor="sp">First password (8 or more characters)</label>
        <input id="sp" className="wf" type="text" required minLength={8} autoComplete="off" value={f.password} onChange={e => setF({ ...f, password: e.target.value })} />
        <div className="k" style={{ marginTop: 6 }}>Give it to them in person; they can change it after signing in.</div>
        <div className="row" style={{ marginTop: 20, justifyContent: "flex-end" }}>
          <button type="button" className="btn g" onClick={onClose}>Cancel</button>
          <button className="btn" disabled={add.isPending}>Add staff member</button>
        </div>
      </form>
    </Modal>
  );
}

function ResetPassword({ user, onClose }: { user: StaffUser; onClose: () => void }) {
  const toast = useToast();
  const [pw, setPw] = useState("");
  const reset = useMutation({
    mutationFn: () => api.updateStaff(user.username, { password: pw }),
    onSuccess: () => { toast(`New password set for ${user.full_name}`); onClose(); },
  });
  return (
    <Modal title={`Reset password · ${user.full_name}`} onClose={onClose}>
      <form onSubmit={e => { e.preventDefault(); reset.mutate(); }}>
        {reset.error && <ErrorBanner error={reset.error} />}
        <label className="lbl" htmlFor="rp">New password (8 or more characters)</label>
        <input id="rp" className="wf" required minLength={8} autoComplete="off" value={pw} onChange={e => setPw(e.target.value)} />
        <div className="k" style={{ marginTop: 6 }}>{user.full_name} will be signed out everywhere.</div>
        <div className="row" style={{ marginTop: 20, justifyContent: "flex-end" }}>
          <button type="button" className="btn g" onClick={onClose}>Cancel</button>
          <button className="btn" disabled={reset.isPending || pw.length < 8}>Set password</button>
        </div>
      </form>
    </Modal>
  );
}

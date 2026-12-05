import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Booking, type BookingStatus, type ContactChannel } from "../api";
import { ErrorBanner, Icon, MarginTag, SeasonTag, fmtDate, pct, useCurrency, useToast } from "../lib";
import { RouteMap } from "./RouteMap";

export const stopsOf = (b: { pickup: string; destinations: string[]; dropoff: string }) => [b.pickup, ...b.destinations, b.dropoff];

export function BookingsTable({ list, minMargin, onOpen }: { list: Booking[]; minMargin: number; onOpen: (b: Booking) => void }) {
  const { money } = useCurrency();
  if (!list.length) return <div className="empty">No bookings here yet. Bookings from the mobile app and accepted quotations appear here.</div>;
  return (
    <div className="tw">
      <table style={{ minWidth: 980 }}>
        <thead><tr><th>Booking</th><th>Start</th><th>Client</th><th>Route</th><th>Vehicle</th><th>Source</th><th className="num">Revenue</th><th className="num">Cost</th><th>Margin</th><th>Status</th></tr></thead>
        <tbody>
          {list.map(b => (
            <tr key={b.id} className={"click" + (b.status === "Cancelled" || b.status === "Declined" ? " off" : "") + (b.status === "Pending" ? " pending" : "")} onClick={() => onOpen(b)}>
              <td style={{ whiteSpace: "nowrap" }}>{b.id}</td>
              <td style={{ whiteSpace: "nowrap" }}>{fmtDate(b.start_date)}</td>
              <td>{b.lead_traveller}<div className="k">{b.country ?? ""}</div></td>
              <td style={{ maxWidth: 260 }}>{stopsOf(b).join(" → ")}</td>
              <td style={{ whiteSpace: "nowrap" }}>{b.vehicle} · {b.group_size}</td>
              <td><span className="tag" style={b.source === "Mobile app" ? { background: "var(--ice)", color: "var(--deep)" } : {}}>{b.source}</span></td>
              <td className="num">{money(b.selling_price_lkr)}</td>
              <td className="num">{money(b.predicted_cost_lkr)}</td>
              <td>{b.status === "Cancelled" || b.status === "Declined" ? "—" : <MarginTag m={b.margin} min={minMargin} />}</td>
              <td><StatusTag s={b.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export const STATUS_LABEL: Record<string, string> = { Pending: "New request" };
export const StatusTag = ({ s }: { s: string }) => (
  <span className={"tag " + s.toLowerCase()} style={
    s === "Confirmed" ? { background: "var(--ice)", color: "var(--deep)" }
      : s === "Completed" ? { background: "#DDF5E8", color: "#11663F" }
        : s === "Sent" ? { background: "#FFF1CC", color: "#7A5200" }
          : s === "Accepted" ? { background: "var(--ice)", color: "var(--deep)" }
            : {}
  }>{STATUS_LABEL[s] ?? s}</span>
);

/* ---------------- contacting the client ---------------- */
const firstName = (b: Booking) => b.lead_traveller.split(" ")[0];
function tripSummary(b: Booking, money: (v: number) => string) {
  return `Booking ${b.id}\nRoute: ${stopsOf(b).join(" > ")}\nStart: ${fmtDate(b.start_date)} for ${b.days} days\n` +
    `Vehicle: ${b.vehicle} for ${b.group_size} people\nPrice: ${money(b.selling_price_lkr)} (${b.payment_option})`;
}
/** WhatsApp number: digits only, Sri Lankan 07x numbers get the +94 country code. */
export const waNumber = (phone: string) => { const d = phone.replace(/\D/g, ""); return d.startsWith("0") ? "94" + d.slice(1) : d; };

function ContactClient({ b }: { b: Booking }) {
  const { money } = useCurrency();
  const qc = useQueryClient();
  const log = useMutation({
    mutationFn: (c: ContactChannel) => api.logContact(b.id, c),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["bookings"] }),
  });
  const greeting = `Dear ${firstName(b)},\n\nThank you for booking your Sri Lanka transport with CeylonGo.\n\n${tripSummary(b, money)}\n\n`;
  const mail = b.email && `mailto:${b.email}?subject=${encodeURIComponent(`Your CeylonGo booking ${b.id}`)}&body=${encodeURIComponent(greeting + "Kind regards,\nCeylonGo team")}`;
  const wa = b.phone && `https://wa.me/${waNumber(b.phone)}?text=${encodeURIComponent(`Hello ${firstName(b)}, this is CeylonGo about your booking ${b.id} (${stopsOf(b).join(" > ")}, ${fmtDate(b.start_date)}).`)}`;
  return (
    <div className="wc" style={{ marginTop: 14 }}>
      <b>Contact the client</b>
      <div className="contact" style={{ marginTop: 10 }}>
        {mail ? <a className="btn g sm" href={mail} onClick={() => log.mutate("Email")}><Icon name="mail" size={15} /> Email</a>
          : <button className="btn g sm" disabled title="No email address">Email</button>}
        {wa ? <a className="btn g sm" href={wa} target="_blank" rel="noopener" onClick={() => log.mutate("WhatsApp")}><Icon name="chat" size={15} /> WhatsApp</a>
          : <button className="btn g sm" disabled title="No phone number">WhatsApp</button>}
        {b.phone ? <a className="btn g sm" href={`tel:${b.phone.replace(/\s/g, "")}`} onClick={() => log.mutate("Phone call")}><Icon name="phone" size={15} /> Call</a>
          : <button className="btn g sm" disabled title="No phone number">Call</button>}
      </div>
      <div className="k" style={{ marginTop: 10 }}>
        {[b.email, b.phone].filter(Boolean).join(" · ") || "The client gave no email or phone number."}
        {b.last_contact && <div style={{ marginTop: 4 }}>Last contact: {b.last_contact}</div>}
      </div>
    </div>
  );
}

/* ---------------- confirm or decline a request from the mobile app ---------------- */
const DECLINE_REASONS = [
  "Sorry, we have no vehicle free on those dates.",
  "Sorry, we cannot run this route with the vehicle chosen. Please contact us for another option.",
  "Please contact us to change the dates or the group size, then book again.",
];
function Decide({ b, driver, onDone }: { b: Booking; driver: { driver_name: string; driver_phone: string; vehicle_detail: string }; onDone: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [msg, setMsg] = useState(`Hi ${firstName(b)}, your CeylonGo transport from ${b.pickup} on ${fmtDate(b.start_date)} is confirmed. Your driver will call you the day before the trip.`);
  const done = (text: string) => { ["bookings", "finance"].forEach(k => qc.invalidateQueries({ queryKey: [k] })); toast(text); onDone(); };
  const confirm_ = useMutation({
    mutationFn: () => api.confirmBooking(b.id, {
      message: msg, driver_name: driver.driver_name || null, driver_phone: driver.driver_phone || null, vehicle_detail: driver.vehicle_detail || null,
    }),
    onSuccess: () => done(`${b.id} confirmed – ${firstName(b)} will see it in the app`),
  });
  const decline = useMutation({
    mutationFn: () => api.declineBooking(b.id, { message: msg }),
    onSuccess: () => done(`${b.id} declined – ${firstName(b)} will see your reason in the app`),
  });
  const busy = confirm_.isPending || decline.isPending;
  return (
    <div className="wc decide" style={{ marginTop: 14 }}>
      <div className="row sp"><b>New booking request from the mobile app</b><span className="k">booked {fmtDate(b.created_at)}</span></div>
      <div className="k" style={{ margin: "6px 0 0" }}>Check a vehicle and driver are free, then confirm or decline. The client sees your message in the app.</div>
      <label className="lbl" htmlFor="cm">Message to the client</label>
      <textarea id="cm" className="wf" rows={4} style={{ height: "auto", padding: 10 }} value={msg} onChange={e => setMsg(e.target.value)} maxLength={1000} />
      <div className="row wrap" style={{ gap: 6, marginTop: 8 }}>
        <span className="k">Decline reasons:</span>
        {DECLINE_REASONS.map(r => <button key={r} className="btn sm g" title={r} onClick={() => setMsg(`Hi ${firstName(b)}, ${r.charAt(0).toLowerCase()}${r.slice(1)}`)}>{r.split(" ").slice(0, 4).join(" ")}…</button>)}
      </div>
      <div className="row wrap" style={{ marginTop: 14 }}>
        <button className="btn" disabled={busy} onClick={() => confirm_.mutate()}><Icon name="check" size={16} /> Confirm booking</button>
        <button className="btn o" disabled={busy || !msg.trim()} onClick={() => window.confirm(`Decline ${b.id} for ${b.lead_traveller}?`) && decline.mutate()}><Icon name="x" size={14} /> Decline</button>
      </div>
      {driver.driver_name && <div className="k" style={{ marginTop: 8 }}>Driver {driver.driver_name} will be saved with the confirmation.</div>}
      {(confirm_.error || decline.error) && <div style={{ marginTop: 12 }}><ErrorBanner error={confirm_.error ?? decline.error} /></div>}
    </div>
  );
}

/** Side panel: everything about one booking, and what staff can change. */
export function BookingDrawer({ booking, onClose }: { booking: Booking; onClose: () => void }) {
  const { money } = useCurrency();
  const toast = useToast();
  const qc = useQueryClient();
  const nav = useNavigate();
  const [f, setF] = useState({
    driver_name: booking.driver_name ?? "", driver_phone: booking.driver_phone ?? "",
    vehicle_detail: booking.vehicle_detail ?? "", actual_cost_lkr: booking.actual_cost_lkr?.toString() ?? "",
    notes: booking.notes ?? "", status: booking.status as BookingStatus,
  });
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);
  const stops = stopsOf(booking);
  const route = useQuery({ queryKey: ["route", stops], queryFn: () => api.route(stops), staleTime: Infinity });

  const save = useMutation({
    mutationFn: () => api.updateBooking(booking.id, {
      driver_name: f.driver_name || null, driver_phone: f.driver_phone || null, vehicle_detail: f.vehicle_detail || null,
      actual_cost_lkr: f.actual_cost_lkr ? Number(f.actual_cost_lkr) : null, notes: f.notes || null,
      ...(f.status !== booking.status && (f.status === "Confirmed" || f.status === "Completed") ? { status: f.status } : {}),
    }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["bookings"] }); qc.invalidateQueries({ queryKey: ["finance"] }); toast(`${booking.id} saved`); onClose(); },
    onError: e => toast((e as Error).message, true),
  });
  const cancel = useMutation({
    mutationFn: () => api.cancelBooking(booking.id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["bookings"] }); qc.invalidateQueries({ queryKey: ["finance"] }); toast(`${booking.id} cancelled`); onClose(); },
    onError: e => toast((e as Error).message, true),
  });

  const actual = f.actual_cost_lkr ? Number(f.actual_cost_lkr) : null;
  const realProfit = actual != null ? booking.selling_price_lkr - actual : null;
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });

  // Mini map: stop positions from the road legs.
  const legs = route.data?.legs ?? [];
  const mapStops = legs.length ? stops.map((n, i) => {
    const pt = i < legs.length ? legs[i].path[0] : legs[legs.length - 1].path.at(-1)!;
    return { name: n, lat: pt[0], lng: pt[1] };
  }) : [];

  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-label={"Booking " + booking.id}>
        <div className="row sp" style={{ marginBottom: 14 }}>
          <div><div className="k">{booking.source} · booked {fmtDate(booking.created_at)}</div><h2 style={{ margin: "2px 0 0" }}>{booking.id}</h2></div>
          <button className="btn g sm" onClick={onClose} aria-label="Close"><Icon name="x" size={14} /></button>
        </div>

        {booking.status === "Pending" && <Decide b={booking} driver={f} onDone={onClose} />}
        {booking.status !== "Pending" && booking.handled_by && (
          <div className={"banner " + (booking.status === "Declined" ? "err" : "info")} style={{ marginBottom: 14 }}>
            <Icon name={booking.status === "Declined" ? "x" : "check"} />
            <span>{booking.status === "Declined" ? "Declined" : booking.source === "Staff quote" ? "Booked from a quotation" : "Confirmed"} by {booking.handled_by}{booking.handled_at ? `, ${fmtDate(booking.handled_at)}` : ""}
              {booking.client_message && <><br /><span style={{ fontWeight: 500 }}>Message to client: “{booking.client_message}”</span></>}</span>
          </div>
        )}

        <div style={{ marginTop: booking.status === "Pending" ? 14 : 0 }}>
          {mapStops.length > 0 && <RouteMap stops={mapStops} legs={legs} onRoads={route.data?.on_roads} height={230} />}
        </div>

        <div className="wc" style={{ marginTop: 14 }}>
          <div className="li"><span>Client</span><b>{booking.lead_traveller}</b></div>
          {booking.email && <div className="li"><span>Email</span><b>{booking.email}</b></div>}
          {booking.phone && <div className="li"><span>Phone</span><b>{booking.phone}</b></div>}
          {booking.flight_no && <div className="li"><span>Flight</span><b>{booking.flight_no}</b></div>}
          {booking.pickup_detail && <div className="li"><span>Pickup point</span><b style={{ whiteSpace: "normal", textAlign: "right" }}>{booking.pickup_detail}</b></div>}
          <div className="li"><span>Route</span><b style={{ whiteSpace: "normal", textAlign: "right" }}>{stops.join(" → ")}</b></div>
          <div className="li"><span>Dates</span><b>{fmtDate(booking.start_date)} · {booking.days} days</b></div>
          <div className="li"><span>Vehicle</span><b>{booking.vehicle} · {booking.group_size} pax</b></div>
          <div className="li"><span>Season · distance</span><b><SeasonTag s={booking.season} /> {Math.round(booking.distance_km)} km</b></div>
          <div className="li"><span>Payment</span><b>{booking.payment_option}</b></div>
        </div>

        <ContactClient b={booking} />

        <div className="wc" style={{ marginTop: 14 }}>
          <b>Profit</b>
          <div className="li"><span>Selling price</span><b>{money(booking.selling_price_lkr)}</b></div>
          <div className="li"><span>Predicted transport cost</span><b>{money(booking.predicted_cost_lkr)}</b></div>
          <div className="li"><span>Expected profit</span><b>{money(booking.profit_lkr)} · {pct(booking.margin)}</b></div>
          {realProfit != null && <div className="li"><span>Real profit (after trip)</span><b style={{ color: realProfit < 0 ? "var(--warn)" : "var(--deep)" }}>{money(realProfit)} · {pct(realProfit / booking.selling_price_lkr)}</b></div>}
        </div>

        <div className="wc" style={{ marginTop: 14 }}>
          <b>Driver & trip records</b>
          <div className="fg">
            <div><label className="lbl" htmlFor="dn">Driver name</label><input id="dn" className="wf" value={f.driver_name} onChange={set("driver_name")} /></div>
            <div><label className="lbl" htmlFor="dp">Driver phone</label><input id="dp" className="wf" value={f.driver_phone} onChange={set("driver_phone")} /></div>
          </div>
          <label className="lbl" htmlFor="vd">Vehicle (model · plate)</label><input id="vd" className="wf" value={f.vehicle_detail} onChange={set("vehicle_detail")} placeholder="Toyota KDH · WP PE-4521" />
          <div className="fg">
            <div><label className="lbl" htmlFor="st">Status</label>
              <select id="st" className="wf" value={f.status} onChange={set("status")} disabled={!["Confirmed", "Completed"].includes(booking.status)}>
                {["Confirmed", "Completed"].includes(booking.status)
                  ? <><option>Confirmed</option><option>Completed</option></>
                  : <option value={booking.status}>{STATUS_LABEL[booking.status] ?? booking.status}</option>}
              </select></div>
            <div><label className="lbl" htmlFor="ac">Real cost after the trip (LKR)</label><input id="ac" className="wf" type="number" min="0" value={f.actual_cost_lkr} onChange={set("actual_cost_lkr")} placeholder="For checking the model" /></div>
          </div>
          <label className="lbl" htmlFor="nt">Notes</label><textarea id="nt" className="wf" value={f.notes} onChange={set("notes")} />
          <div className="row wrap" style={{ marginTop: 16 }}>
            <button className="btn" onClick={() => save.mutate()} disabled={save.isPending}><Icon name="check" size={16} /> Save changes</button>
            <button className="btn g" onClick={() => nav(`/route?booking=${booking.id}`)}>
              <Icon name="map" size={16} /> Route planner</button>
            {(booking.status === "Confirmed") && (
              <button className="btn o" disabled={cancel.isPending} onClick={() => confirm(`Cancel ${booking.id} for ${booking.lead_traveller}?`) && cancel.mutate()}>Cancel booking</button>
            )}
          </div>
          {(save.error || cancel.error) && <div style={{ marginTop: 12 }}><ErrorBanner error={save.error ?? cancel.error} /></div>}
        </div>
      </aside>
    </>
  );
}

import { useState } from "react";
import { useNavigate } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Quote, type QuoteStatus } from "../api";
import { StatusTag, stopsOf } from "../components/Bookings";
import { CurrencyButton, ErrorBanner, Icon, MarginTag, PageHead, Spinner, fmtDate, useCurrency, useDraft, useToast } from "../lib";

const FILTERS = ["All", "Draft", "Sent", "Accepted", "Expired"] as const;

export default function Quotations() {
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("All");
  const { money } = useCurrency();
  const { reset } = useDraft();
  const nav = useNavigate();
  const toast = useToast();
  const qc = useQueryClient();
  const quotes = useQuery({ queryKey: ["quotes"], queryFn: api.quotes });
  const cfg = useQuery({ queryKey: ["config"], queryFn: api.config, staleTime: Infinity });
  const all = quotes.data ?? [];
  const list = all.filter(q => filter === "All" || q.status === filter);

  const refresh = () => ["quotes", "bookings", "finance"].forEach(k => qc.invalidateQueries({ queryKey: [k] }));
  const setStatus = useMutation({
    mutationFn: ({ id, s }: { id: string; s: QuoteStatus }) => api.setQuoteStatus(id, s),
    onSuccess: q => { refresh(); toast(`${q.id} marked ${q.status.toLowerCase()}`); },
    onError: e => toast((e as Error).message, true),
  });
  const accept = useMutation({
    mutationFn: (id: string) => api.acceptQuote(id),
    onSuccess: b => { refresh(); toast(`Quotation accepted – booking ${b.id} created`); },
    onError: e => toast((e as Error).message, true),
  });
  const open = (q: Quote) => {
    if (q.status === "Accepted") toast("This quotation is already a booking – opened as a new copy");
    nav(`/planner?quote=${q.id}`);
  };

  return (
    <>
      <PageHead crumb="Transport & Pricing" title="Quotations">
        <CurrencyButton />
        <button className="btn" onClick={() => { reset(); nav("/planner"); }}><Icon name="plus" size={16} /> New quotation</button>
      </PageHead>
      <div className="row wrap" style={{ marginBottom: 14 }}>
        {FILTERS.map(f => (
          <button key={f} className={"btn sm g" + (f === filter ? " on" : "")} onClick={() => setFilter(f)}>
            {f} ({f === "All" ? all.length : all.filter(q => q.status === f).length})
          </button>
        ))}
      </div>
      {quotes.isError && <ErrorBanner error={quotes.error} retry={() => quotes.refetch()} />}
      <div className="wc">
        {quotes.isPending ? <div className="empty"><Spinner /></div> : !list.length ? (
          <div className="empty">{all.length ? "No quotations in this view." : "No quotations yet. Price a trip in the Travel Budget Planner and save it."}</div>
        ) : (
          <div className="tw">
            <table style={{ minWidth: 1000 }}>
              <thead><tr><th>Quote</th><th>Client</th><th>Route</th><th>Start</th><th>Vehicle</th><th className="num">Predicted cost</th><th className="num">Price</th><th>Margin</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {list.map(q => (
                  <tr key={q.id}>
                    <td style={{ whiteSpace: "nowrap" }}>{q.id}<div className="k">{fmtDate(q.created_at)}</div></td>
                    <td>{q.client_name}<div className="k">{q.client_email ?? ""}</div></td>
                    <td style={{ minWidth: 200, maxWidth: 280 }}>{stopsOf(q).join(" → ")}</td>
                    <td style={{ whiteSpace: "nowrap" }}>{fmtDate(q.start_date)}<div className="k">{q.days} days</div></td>
                    <td style={{ whiteSpace: "nowrap" }}>{q.vehicle} · {q.group_size}</td>
                    <td className="num">{money(q.predicted_cost_lkr)}</td>
                    <td className="num">{money(q.selling_price_lkr)}</td>
                    <td><MarginTag m={q.margin} min={cfg.data?.margin ?? 0.175} /></td>
                    <td><StatusTag s={q.status} />{q.booking_id && <div className="k">{q.booking_id}</div>}</td>
                    <td>
                      <div className="row" style={{ gap: 6 }}>
                        <button className="btn sm g" onClick={() => open(q)}>{q.status === "Accepted" ? "Copy" : "Open"}</button>
                        {q.status === "Draft" && <button className="btn sm g" onClick={() => setStatus.mutate({ id: q.id, s: "Sent" })}>Mark sent</button>}
                        {(q.status === "Sent" || q.status === "Draft") && <button className="btn sm" disabled={accept.isPending} onClick={() => accept.mutate(q.id)}>Accept → booking</button>}
                        {q.status === "Sent" && <button className="btn sm g" onClick={() => setStatus.mutate({ id: q.id, s: "Expired" })}>Expire</button>}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}

"use strict";
const $ = id => document.getElementById(id);
const queue = $("queue"), status = $("status"), propose = $("propose"), form = $("decision");
let selected, busy = false;
const labels = { invoice:"Invoice", order:"Purchase order", receipt:"Goods receipt", duplicate_of:"Earlier invoice" };
const fields = { supplier:"Supplier", sku:"SKU", currency:"Currency", qty:"Quantity", unit_cents:"Unit price", tolerance_cents:"Price tolerance" };
const make = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
async function api(path, data) {
  const r = await fetch(path, data ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)} : {});
  const body = await r.json();
  if (!r.ok) throw new Error(body.error || "Request failed");
  return body;
}
const casePath = id => "/api/cases/" + encodeURIComponent(id);
async function refreshQueue() {
  const items = await api("/api/cases");
  const previous = document.activeElement?.dataset?.caseId;
  queue.replaceChildren();
  for (const item of items) {
    const li = make("li",undefined,"list-group-item p-0"), b = make("button",undefined,"btn btn-light w-100 text-start");
    b.type = "button"; b.dataset.caseId = item.id; b.setAttribute("aria-current", String(item.id === selected));
    b.append(make("small", item.id + (item.decision ? " · " + item.decision.toUpperCase() : "")), make("span",item.title));
    b.addEventListener("click", () => { if (!busy) open(item.id, true); });
    li.append(b); queue.append(li);
    if (previous === item.id) b.focus();
  }
  return items;
}
function display({case: c, review}) {
  $("caseId").textContent = c.id;
  $("caseTitle").textContent = c.title;
  const records = $("records"); records.replaceChildren();
  for (const [key, label] of Object.entries(labels)) {
    if (key === "duplicate_of" && !c[key]) continue;
    const section = make("div",undefined,"card record"), values = c[key];
    section.append(make("h3",label));
    if (!values || typeof values === "string") section.append(make("p", values || "Not provided"));
    else {
      const dl = make("dl");
      for (const [field,value] of Object.entries(values)) {
        const rendered = field.endsWith("_cents") ? (value/100).toFixed(2) + " USD" : String(value);
        dl.append(make("dt",fields[field] || field),make("dd",rendered));
      }
      section.append(dl);
    }
    records.append(section);
  }
  const result = $("result"); result.replaceChildren();
  propose.hidden = Boolean(review); form.hidden = !review || Boolean(review.decision);
  if (!review) return;
  const p = review.proposal;
  const summary = make("div",undefined,p.action === "release_to_review" ? "alert alert-success" : "alert alert-warning");
  summary.append(make("h3","Suggested route"),make("p",p.summary),make("p","Evidence: " + p.refs.map(ref => labels[ref]).join(", "),"mb-0"));
  result.append(summary);
  if (p.draft) result.append(make("h3","Unverified model draft"),make("p",p.draft));
  const trace = make("details",undefined,"trace"), steps = make("ol");
  trace.append(make("summary","Audit trail · " + p.origin + " · " + p.policy));
  p.trace.forEach(x => steps.append(make("li",x.tool + ": " + (Array.isArray(x.result) ? x.result.join(", ") : x.result))));
  review.events.forEach(x => steps.append(make("li",x.event + " · " + x.at)));
  trace.append(steps); result.append(trace);
  if (review.decision) result.append(make("h3",review.decision === "approve" ? "Route approved" : "Route rejected"),make("p",review.reason));
}
async function open(id, focus) {
  busy = true;
  try {
    const data = await api(casePath(id));
    selected = id;
    form.reset(); status.textContent = "";
    display(data);
    for (const b of queue.querySelectorAll("button")) b.setAttribute("aria-current",String(b.dataset.caseId === id));
    if (focus) $("workspace").focus();
  } catch (e) { status.textContent = e.message; }
  finally { busy = false; }
}
async function action(path, payload, message, focus) {
  if (busy || !selected) return;
  busy = true;
  const controls = [propose, ...form.elements];
  controls.forEach(x => x.disabled = true);
  status.textContent = "Working…";
  try {
    await api(casePath(selected) + path, payload);
    display(await api(casePath(selected)));
    await refreshQueue();
    status.textContent = message;
    controls.forEach(x => x.disabled = false);
    $(focus).focus();
  } catch (e) { status.textContent = e.message; }
  finally { controls.forEach(x => x.disabled = false); busy = false; }
}
propose.addEventListener("click",() => action("/propose",{},"Suggested route ready.","reason"));
form.addEventListener("submit",e => {
  e.preventDefault();
  if (e.submitter && $("reason").value.trim()) action("/decide",{decision:e.submitter.value,reason:$("reason").value},"Decision saved.","workspace");
});
refreshQueue().then(items => items.length && open(items[0].id,false)).catch(e => { status.textContent = e.message; });

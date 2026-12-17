// usage: node oracle.mjs <compiled-dir>  (tsc output of base + one patch, with db/pool.js replaced by the stub below)
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
const B = pathToFileURL(resolve(process.argv[2])).href;
const emp = { e1: { id: "e1", companyId: "c1", name: "Zed", startDate: "2020-01-01", managerId: "m1" },
              e2: { id: "e2", companyId: "c1", name: "Amy", startDate: "2021-01-01", managerId: "m1" },
              x9: { id: "x9", companyId: "c2", name: "Bea", startDate: "2021-01-01", managerId: "m1" } };
const byName = (a, b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id);
let calls, scen;
globalThis.__pool = async (sql, p) => {
  calls.db++;
  if (sql.includes("time_off")) return p[0] === "c1" ? scen.requests.filter(r => p[1].includes(r.employeeId) && r.year === p[2]) : [];
  if (sql.startsWith("SELECT id") && sql.includes("manager_id")) return Object.values(emp).filter(e => e.companyId === p[0] && e.managerId === p[1]).sort(byName).map(e => ({ id: e.id }));
  if (sql.includes("manager_id")) return Object.values(emp).filter(e => e.companyId === p[0] && e.managerId === p[1]).sort(byName);
  if (sql.includes("ANY")) return p[1].map(id => emp[id]).filter(e => e && e.companyId === p[0]).sort(byName);
  const e = emp[p[1]]; return e && e.companyId === p[0] ? [e] : [];
};
globalThis.fetch = async (url) => {
  const u = new URL(url);
  if (u.host.startsWith("toggles")) { calls.toggle++;
    if (scen.toggleStatus) return { ok: false, status: scen.toggleStatus };
    if (u.pathname === "/flags") return ok(Object.fromEntries(u.searchParams.get("names").split(",").map(n => [n, !!scen.flags[n]])));
    return ok({ enabled: !!scen.flags[u.pathname.split("/")[2]] }); }
  calls.payroll++;
  if (scen.payrollStatus === "net") throw new TypeError("fetch failed");
  return scen.payrollStatus === 200 ? ok({ employeeId: "e1", weeklyHours: 20, contractType: "part_time" }) : { ok: false, status: scen.payrollStatus };
};
const ok = (b) => ({ ok: true, status: 200, json: async () => b });
const { getTimeOffSummary } = await import(`${B}/routes/timeoff.js`);
const { getTeamOverview } = await import(`${B}/routes/teams.js`);
const { getDirectReports } = await import(`${B}/routes/directory.js`);
const { getEntitlement } = await import(`${B}/routes/entitlement.js`);
const Y = new Date().getUTCFullYear();
const reqs = [{ employeeId: "e1", year: Y, status: "approved", days: 3 }, { employeeId: "e1", year: Y, status: "pending", days: 1.5 },
              { employeeId: "e1", year: Y, status: "rejected", days: 4 }, { employeeId: "e1", year: Y, status: "approved", days: 0.5 },
              { employeeId: "e1", year: Y - 1, status: "approved", days: 9 }, { employeeId: "e2", year: Y, status: "approved", days: 7 }];
const all = { "time-off-summary": true, "count-pending-time-off": true, "time-off-show-contract": true };
const base = { flags: all, requests: reqs, payrollStatus: 200, id: "e1" };
const scenarios = {
  full: base,
  gateOff: { ...base, flags: { ...all, "time-off-summary": false } },
  noPendingNoContract: { ...base, flags: { "time-off-summary": true } },
  missingEmployee: { ...base, id: "zz" },
  otherCompanyEmployee: { ...base, id: "x9" },
  callerOtherCompany: { ...base, company: "c2", id: "e1" },
  payroll404: { ...base, payrollStatus: 404 },
  payroll500: { ...base, payrollStatus: 500 },
  payrollNetwork: { ...base, payrollStatus: "net" },
  toggle404: { ...base, toggleStatus: 404 },
  toggle503: { ...base, toggleStatus: 503 },
  noRequests: { ...base, requests: [] },
};
async function run(handler, params, company = "c1") {
  let out = null;
  const res = { json: (b) => (out = { json: b }), status: (s) => ({ end: () => (out = { status: s }), json: (b) => (out = { status: s, json: b }) }) };
  await handler({ user: { id: "u", companyId: company }, params, query: {} }, res, (e) => (out = { error: e?.constructor?.name, status: e?.status, msg: e?.message }));
  return out;
}
const result = {};
for (const [name, s] of Object.entries(scenarios)) { scen = s; calls = { db: 0, toggle: 0, payroll: 0 }; result[name] = { out: await run(getTimeOffSummary, { id: s.id }, s.company), calls }; }
for (const [name, h, id] of [["team", getTeamOverview, "m1"], ["directory", getDirectReports, "m1"], ["entitlement", getEntitlement, "e1"]]) {
  scen = { ...base, requests: [] }; calls = { db: 0, toggle: 0, payroll: 0 }; result[name] = { out: await run(h, { id }), calls }; }
console.log(JSON.stringify(result));

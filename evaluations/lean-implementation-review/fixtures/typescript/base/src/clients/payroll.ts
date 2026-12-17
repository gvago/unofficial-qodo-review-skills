import { getJson } from "./http.js";

const BASE = process.env.PAYROLL_URL ?? "http://payroll.internal";

/** Payroll validates its own records: weeklyHours is always a number between 1 and 60. */
export interface PayrollProfile {
  employeeId: string;
  weeklyHours: number;
  contractType: "full_time" | "part_time" | "hourly";
}

export function getPayrollProfile(companyId: string, employeeId: string): Promise<PayrollProfile> {
  return getJson("payroll", `${BASE}/companies/${companyId}/profiles/${employeeId}`);
}

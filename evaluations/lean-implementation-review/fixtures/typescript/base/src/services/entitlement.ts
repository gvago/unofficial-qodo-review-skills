import * as employees from "../db/employees.js";
import { getPayrollProfile } from "../clients/payroll.js";
import { NotFoundError } from "../errors.js";

const BASE_DAYS = 20;

/** Annual paid-leave entitlement in days, scaled by contracted hours and rounded to half days. */
export async function entitlementFor(companyId: string, employeeId: string): Promise<number> {
  const employee = await employees.findById(companyId, employeeId);
  if (!employee) throw new NotFoundError("employee");
  const profile = await getPayrollProfile(companyId, employee.id);
  const fraction = profile.contractType === "full_time" ? 1 : profile.weeklyHours / 40;
  return Math.round(BASE_DAYS * fraction * 2) / 2;
}

import { pool } from "./pool.js";

export interface TimeOffRequest {
  id: string;
  employeeId: string;
  days: number;
  status: "approved" | "pending" | "rejected";
  year: number;
}

export function listForEmployees(companyId: string, employeeIds: string[], year: number): Promise<TimeOffRequest[]> {
  return pool.query<TimeOffRequest>(
    "SELECT t.* FROM time_off t JOIN employees e ON e.id = t.employee_id WHERE e.company_id = $1 AND t.employee_id = ANY($2) AND t.year = $3",
    [companyId, employeeIds, year],
  );
}

import { pool } from "./pool.js";

export interface Employee {
  id: string;
  companyId: string;
  name: string;
  startDate: string; // ISO date
  managerId: string | null;
}

export async function findById(companyId: string, id: string): Promise<Employee | null> {
  const rows = await pool.query<Employee>("SELECT * FROM employees WHERE company_id = $1 AND id = $2", [companyId, id]);
  return rows[0] ?? null;
}

export function findByIds(companyId: string, ids: string[]): Promise<Employee[]> {
  return pool.query<Employee>("SELECT * FROM employees WHERE company_id = $1 AND id = ANY($2) ORDER BY name, id", [companyId, ids]);
}

export async function listReportIds(companyId: string, managerId: string): Promise<string[]> {
  const rows = await pool.query<{ id: string }>("SELECT id FROM employees WHERE company_id = $1 AND manager_id = $2 ORDER BY name, id", [
    companyId,
    managerId,
  ]);
  return rows.map((r) => r.id);
}

export async function update(
  companyId: string,
  id: string,
  patch: Partial<Pick<Employee, "name" | "managerId">>,
): Promise<void> {
  await pool.query(
    "UPDATE employees SET name = COALESCE($3, name), manager_id = COALESCE($4, manager_id) WHERE company_id = $1 AND id = $2",
    [companyId, id, patch.name ?? null, patch.managerId ?? null],
  );
}

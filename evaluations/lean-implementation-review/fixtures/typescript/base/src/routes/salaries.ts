import type { Request, Response, NextFunction } from "express";
import * as employees from "../db/employees.js";
import { pool } from "../db/pool.js";
import { NotFoundError } from "../errors.js";

export async function getSalary(req: Request, res: Response, next: NextFunction) {
  try {
    const employee = await employees.findById(req.user.companyId, req.params.id);
    if (!employee) throw new NotFoundError("employee");
    const [salary] = await pool.query<{ amount: number; currency: string }>(
      "SELECT amount, currency FROM salaries WHERE employee_id = $1 ORDER BY effective_from DESC LIMIT 1",
      [employee.id],
    );
    res.json(salary ?? null);
  } catch (err) {
    next(err);
  }
}

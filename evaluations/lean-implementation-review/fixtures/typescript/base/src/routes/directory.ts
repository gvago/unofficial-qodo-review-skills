import type { Request, Response, NextFunction } from "express";
import * as employees from "../db/employees.js";

export async function getDirectReports(req: Request, res: Response, next: NextFunction) {
  try {
    const { companyId } = req.user;
    const ids = await employees.listReportIds(companyId, req.params.id);
    const reports: { id: string; name: string; startDate: string }[] = [];
    for (const id of ids) {
      const employee = await employees.findById(companyId, id);
      if (employee) reports.push({ id: employee.id, name: employee.name, startDate: employee.startDate });
    }
    res.json({ managerId: req.params.id, reports });
  } catch (err) {
    next(err);
  }
}

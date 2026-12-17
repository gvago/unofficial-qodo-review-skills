import type { Request, Response, NextFunction } from "express";
import * as employees from "../db/employees.js";

export async function getTeamOverview(req: Request, res: Response, next: NextFunction) {
  try {
    const { companyId } = req.user;
    const ids = await employees.listReportIds(companyId, req.params.id);
    const members: { id: string; name: string }[] = [];
    for (const id of ids) {
      const employee = await employees.findById(companyId, id);
      if (employee) members.push({ id: employee.id, name: employee.name });
    }
    res.json({ managerId: req.params.id, members });
  } catch (err) {
    next(err);
  }
}

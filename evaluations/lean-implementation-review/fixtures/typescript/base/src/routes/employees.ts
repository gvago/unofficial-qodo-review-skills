import type { Request, Response, NextFunction } from "express";
import * as employees from "../db/employees.js";
import { NotFoundError } from "../errors.js";

export async function getEmployee(req: Request, res: Response, next: NextFunction) {
  try {
    const employee = await employees.findById(req.user.companyId, req.params.id);
    if (!employee) throw new NotFoundError("employee");
    res.json(employee);
  } catch (err) {
    next(err);
  }
}

export async function updateEmployee(req: Request, res: Response, next: NextFunction) {
  try {
    const { companyId } = req.user;
    const employee = await employees.findById(companyId, req.params.id);
    if (!employee) throw new NotFoundError("employee");
    await employees.update(companyId, employee.id, { name: req.body.name, managerId: req.body.managerId });
    res.status(204).end();
  } catch (err) {
    next(err);
  }
}

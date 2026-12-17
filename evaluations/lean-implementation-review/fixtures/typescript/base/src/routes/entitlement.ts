import type { Request, Response, NextFunction } from "express";
import { entitlementFor } from "../services/entitlement.js";

export async function getEntitlement(req: Request, res: Response, next: NextFunction) {
  try {
    res.json({ employeeId: req.params.id, days: await entitlementFor(req.user.companyId, req.params.id) });
  } catch (err) {
    next(err);
  }
}

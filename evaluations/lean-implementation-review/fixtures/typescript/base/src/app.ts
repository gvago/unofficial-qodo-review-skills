import express from "express";
import { AppError } from "./errors.js";
import { getEmployee, updateEmployee } from "./routes/employees.js";
import { getSalary } from "./routes/salaries.js";
import { getTeamOverview } from "./routes/teams.js";
import { getDirectReports } from "./routes/directory.js";
import { getEntitlement } from "./routes/entitlement.js";

declare global {
  namespace Express {
    interface Request {
      user: { id: string; companyId: string };
    }
  }
}

export const app = express();
app.use(express.json());

app.get("/employees/:id", getEmployee);
app.patch("/employees/:id", updateEmployee);
app.get("/employees/:id/salary", getSalary);
app.get("/managers/:id/team", getTeamOverview);
app.get("/managers/:id/directory", getDirectReports);
app.get("/employees/:id/entitlement", getEntitlement);

app.use((err: unknown, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
  if (err instanceof AppError) return res.status(err.status).json({ code: err.code, message: err.message });
  res.status(500).json({ code: "INTERNAL" });
});

export class AppError extends Error {
  constructor(message: string, public readonly code: string, public readonly status: number) {
    super(message);
  }
}

export class NotFoundError extends AppError {
  constructor(what: string) {
    super(`${what} not found`, "NOT_FOUND", 404);
  }
}

export class ForbiddenError extends AppError {
  constructor() {
    super("forbidden", "FORBIDDEN", 403);
  }
}

/** Any failed call to another service. `upstreamStatus` is 0 when no HTTP response arrived. */
export class UpstreamError extends AppError {
  constructor(public readonly service: string, public readonly upstreamStatus: number) {
    super(`${service} responded ${upstreamStatus}`, "UPSTREAM", 502);
  }
}

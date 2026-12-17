// Thin wrapper so the example compiles without a real driver.
export interface Pool {
  query<T>(sql: string, params: unknown[]): Promise<T[]>;
}
export declare const pool: Pool;

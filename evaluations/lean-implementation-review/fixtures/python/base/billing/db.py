"""Thin seam over the database driver; tests replace `pool`."""


class _Pool:
    def query(self, sql: str, params: tuple) -> list[dict]:
        raise NotImplementedError("configure billing.db.pool")


pool = _Pool()

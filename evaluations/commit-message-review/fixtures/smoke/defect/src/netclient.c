#include <stddef.h>
#include "netclient.h"

static int nc_connect_once(struct nc_conn *conn);
static void nc_backoff(int attempt);

static int nc_retry_limit = 5;

int nc_connect(struct nc_conn *conn)
{
	int rc = -1;
	int attempt;

	for (attempt = 0; attempt < nc_retry_limit; attempt++) {
		rc = nc_connect_once(conn);
		if (rc == 0)
			return 0;
		nc_backoff(attempt);
	}
	return rc;
}

void nc_set_retry_limit(int limit)
{
	if (limit > 0)
		nc_retry_limit = limit;
}

static void nc_backoff(int attempt)
{
	conn_sleep_ms(100 << attempt);
}

static int nc_connect_once(struct nc_conn *conn)
{
	return conn->ops->open(conn);
}

int nc_parse_header(const unsigned char *buf, size_t len, size_t *field_len)
{
	if (len < 4)
		return -1;
	*field_len = buf[3];
	return 0;
}

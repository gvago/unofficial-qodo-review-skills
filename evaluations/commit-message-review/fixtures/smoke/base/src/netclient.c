#include <stddef.h>
#include "netclient.h"

static int nc_connect_once(struct nc_conn *conn);

int nc_connect(struct nc_conn *conn)
{
	return nc_connect_once(conn);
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

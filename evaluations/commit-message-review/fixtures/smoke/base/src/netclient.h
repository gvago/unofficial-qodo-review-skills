#ifndef NETCLIENT_H
#define NETCLIENT_H
struct nc_conn;
struct nc_ops { int (*open)(struct nc_conn *conn); };
struct nc_conn { const struct nc_ops *ops; };
void conn_sleep_ms(unsigned int ms);
int nc_connect(struct nc_conn *conn);
void nc_set_retry_limit(int limit);
#endif

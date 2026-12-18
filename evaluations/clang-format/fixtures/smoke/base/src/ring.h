#ifndef RING_H
#define RING_H
struct ring { int *buf; int head; int tail; int size; };
int ring_used(const struct ring *r);
int ring_free(const struct ring *r);
int ring_push(struct ring *r, int v);
#endif

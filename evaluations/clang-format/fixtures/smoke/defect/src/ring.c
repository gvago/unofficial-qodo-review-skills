#include "ring.h"

int ring_free(const struct ring *r)
{
	return r->size - ring_used(r);
}

int ring_push(struct ring *r, int v) {
    if(ring_free(r)==0) return -1;
    r->buf[r->head]=v;
    r->head = (r->head+1) % r->size;
    return 0;
}

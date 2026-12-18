#include "ring.h"

int ring_free(const struct ring *r)
{
	return r->size - ring_used(r);
}

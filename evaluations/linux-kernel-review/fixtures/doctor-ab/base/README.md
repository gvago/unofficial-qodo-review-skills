# acme-sensor driver

Out-of-tree staging copy of the ACME I2C environmental sensor driver
(`drivers/misc/acme_sensor/`). Samples arrive through a threaded interrupt and
are read from `/dev/acme_sensor`. Built against the current mainline kernel.

Locking (see `acme_sensor.h`): `io_lock` serializes bus transfers, `cfg_lock`
protects configuration, `lock` (spinlock) protects the sample ring and
counters. When both mutexes are needed, take `io_lock` before `cfg_lock`.

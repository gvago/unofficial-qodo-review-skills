/* SPDX-License-Identifier: GPL-2.0 */
#ifndef ACME_SENSOR_H
#define ACME_SENSOR_H

#include <linux/i2c.h>
#include <linux/miscdevice.h>
#include <linux/mutex.h>
#include <linux/spinlock.h>
#include <linux/types.h>
#include <linux/workqueue.h>

#define ACME_RING_SIZE		64

#define ACME_REG_CTRL		0x00
#define ACME_REG_SAMPLE		0x01
#define ACME_REG_MODE		0x02
#define ACME_REG_THRESH		0x03

#define ACME_CTRL_RESET		0x80
#define ACME_MODE_IDLE		0x00

#define ACME_ALERT_BUF_LEN	64

struct acme_sample {
	u8 value;
	u64 timestamp_ns;
};

struct acme_sensor {
	struct device *dev;
	struct i2c_client *client;
	struct miscdevice misc;
	int irq;

	struct mutex io_lock;	/* serializes bus transfers; taken before cfg_lock */
	struct mutex cfg_lock;	/* protects mode */
	u8 mode;

	spinlock_t lock;	/* protects ring, head, tail, overruns, threshold, alerts */
	struct acme_sample ring[ACME_RING_SIZE];
	unsigned int head;
	unsigned int tail;
	unsigned long overruns;
	u8 threshold;
	unsigned long alerts;

	u32 hysteresis;
	const char *label;
	struct work_struct alert_work;
	char *alert_buf;
};

int acme_hw_read(struct acme_sensor *s, u8 reg, u8 *val);
int acme_hw_write(struct acme_sensor *s, u8 reg, u8 val);
int acme_hw_reset(struct acme_sensor *s);

#endif /* ACME_SENSOR_H */

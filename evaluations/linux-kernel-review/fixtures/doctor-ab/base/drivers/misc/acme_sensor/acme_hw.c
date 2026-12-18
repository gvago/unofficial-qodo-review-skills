// SPDX-License-Identifier: GPL-2.0
/* Bus access helpers. All helpers may sleep. */
#include "acme_sensor.h"

int acme_hw_read(struct acme_sensor *s, u8 reg, u8 *val)
{
	int ret;

	mutex_lock(&s->io_lock);
	ret = i2c_smbus_read_byte_data(s->client, reg);
	mutex_unlock(&s->io_lock);
	if (ret < 0)
		return ret;
	*val = ret;
	return 0;
}

int acme_hw_write(struct acme_sensor *s, u8 reg, u8 val)
{
	int ret;

	mutex_lock(&s->io_lock);
	ret = i2c_smbus_write_byte_data(s->client, reg, val);
	mutex_unlock(&s->io_lock);
	return ret;
}

int acme_hw_reset(struct acme_sensor *s)
{
	int ret;

	mutex_lock(&s->io_lock);
	mutex_lock(&s->cfg_lock);
	ret = i2c_smbus_write_byte_data(s->client, ACME_REG_CTRL, ACME_CTRL_RESET);
	if (!ret)
		s->mode = ACME_MODE_IDLE;
	mutex_unlock(&s->cfg_lock);
	mutex_unlock(&s->io_lock);
	return ret;
}

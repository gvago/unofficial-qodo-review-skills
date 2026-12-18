// SPDX-License-Identifier: GPL-2.0
/* ACME I2C environmental sensor */
#include <linux/fs.h>
#include <linux/interrupt.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/mod_devicetable.h>
#include <linux/mutex.h>
#include <linux/slab.h>
#include <linux/uaccess.h>

#include "acme_sensor.h"

static void acme_push_sample(struct acme_sensor *s, u8 value)
{
	unsigned long flags;
	unsigned int next;

	spin_lock_irqsave(&s->lock, flags);
	next = (s->head + 1) % ACME_RING_SIZE;
	if (next == s->tail) {
		s->overruns++;
	} else {
		s->ring[s->head].value = value;
		s->ring[s->head].timestamp_ns = ktime_get_ns();
		s->head = next;
	}
	spin_unlock_irqrestore(&s->lock, flags);
}

static irqreturn_t acme_irq_thread(int irq, void *data)
{
	struct acme_sensor *s = data;
	u8 value;

	if (acme_hw_read(s, ACME_REG_SAMPLE, &value))
		return IRQ_NONE;
	acme_push_sample(s, value);
	return IRQ_HANDLED;
}

static ssize_t acme_read(struct file *file, char __user *buf, size_t count,
			 loff_t *ppos)
{
	struct acme_sensor *s = container_of(file->private_data,
					     struct acme_sensor, misc);
	struct acme_sample sample = {};
	unsigned long flags;
	bool have = false;

	if (count < sizeof(sample))
		return -EINVAL;

	spin_lock_irqsave(&s->lock, flags);
	if (s->tail != s->head) {
		sample.value = s->ring[s->tail].value;
		sample.timestamp_ns = s->ring[s->tail].timestamp_ns;
		s->tail = (s->tail + 1) % ACME_RING_SIZE;
		have = true;
	}
	spin_unlock_irqrestore(&s->lock, flags);

	if (!have)
		return -EAGAIN;
	if (copy_to_user(buf, &sample, sizeof(sample)))
		return -EFAULT;
	return sizeof(sample);
}

static const struct file_operations acme_fops = {
	.owner = THIS_MODULE,
	.read = acme_read,
	.llseek = noop_llseek,
};

static int acme_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct acme_sensor *s;
	int ret;

	s = devm_kzalloc(dev, sizeof(*s), GFP_KERNEL);
	if (!s)
		return -ENOMEM;

	s->dev = dev;
	s->client = client;
	s->irq = client->irq;
	spin_lock_init(&s->lock);
	i2c_set_clientdata(client, s);

	ret = devm_mutex_init(dev, &s->io_lock);
	if (ret)
		return ret;
	ret = devm_mutex_init(dev, &s->cfg_lock);
	if (ret)
		return ret;

	ret = acme_hw_reset(s);
	if (ret)
		return dev_err_probe(dev, ret, "reset failed\n");

	ret = devm_request_threaded_irq(dev, s->irq, NULL, acme_irq_thread,
					IRQF_ONESHOT, "acme_sensor", s);
	if (ret)
		return dev_err_probe(dev, ret, "irq request failed\n");

	s->misc.minor = MISC_DYNAMIC_MINOR;
	s->misc.name = "acme_sensor";
	s->misc.fops = &acme_fops;
	s->misc.parent = dev;
	return misc_register(&s->misc);
}

static void acme_remove(struct i2c_client *client)
{
	struct acme_sensor *s = i2c_get_clientdata(client);

	misc_deregister(&s->misc);
}

static const struct of_device_id acme_of_match[] = {
	{ .compatible = "acme,env-sensor" },
	{ }
};
MODULE_DEVICE_TABLE(of, acme_of_match);

static struct i2c_driver acme_driver = {
	.driver = {
		.name = "acme_sensor",
		.of_match_table = acme_of_match,
	},
	.probe = acme_probe,
	.remove = acme_remove,
};
module_i2c_driver(acme_driver);

MODULE_DESCRIPTION("ACME I2C environmental sensor");
MODULE_LICENSE("GPL");

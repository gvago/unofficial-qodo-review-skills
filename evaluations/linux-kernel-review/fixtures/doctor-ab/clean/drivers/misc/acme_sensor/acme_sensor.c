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
#include <linux/of.h>
#include <linux/sysfs.h>
#include <linux/workqueue.h>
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

static void acme_alert_work(struct work_struct *work)
{
	struct acme_sensor *s = container_of(work, struct acme_sensor, alert_work);
	unsigned long flags, alerts;

	spin_lock_irqsave(&s->lock, flags);
	alerts = s->alerts;
	spin_unlock_irqrestore(&s->lock, flags);

	snprintf(s->alert_buf, ACME_ALERT_BUF_LEN,
		 "%s: threshold exceeded (%lu alerts)", s->label, alerts);
	dev_warn_ratelimited(s->dev, "%s\n", s->alert_buf);
	sysfs_notify(&s->dev->kobj, NULL, "alerts");
}

static void acme_cancel_alert_work(void *data)
{
	struct acme_sensor *s = data;

	cancel_work_sync(&s->alert_work);
}

static irqreturn_t acme_irq_thread(int irq, void *data)
{
	struct acme_sensor *s = data;
	u8 value;
	unsigned long flags;
	bool alert;


	if (acme_hw_read(s, ACME_REG_SAMPLE, &value))
		return IRQ_NONE;
	acme_push_sample(s, value);
	spin_lock_irqsave(&s->lock, flags);
	alert = value > s->threshold + s->hysteresis;
	if (alert)
		s->alerts++;
	spin_unlock_irqrestore(&s->lock, flags);
	if (alert)
		schedule_work(&s->alert_work);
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

static ssize_t threshold_show(struct device *dev, struct device_attribute *attr,
			      char *buf)
{
	struct acme_sensor *s = dev_get_drvdata(dev);
	unsigned long flags;
	u8 val;

	spin_lock_irqsave(&s->lock, flags);
	val = s->threshold;
	spin_unlock_irqrestore(&s->lock, flags);
	return sysfs_emit(buf, "%u\n", val);
}

static ssize_t threshold_store(struct device *dev, struct device_attribute *attr,
			       const char *buf, size_t count)
{
	struct acme_sensor *s = dev_get_drvdata(dev);
	unsigned long flags;
	u8 val;
	int ret;

	ret = kstrtou8(buf, 0, &val);
	if (ret)
		return ret;

	ret = acme_hw_write(s, ACME_REG_THRESH, val);
	if (ret)
		return ret;

	spin_lock_irqsave(&s->lock, flags);
	s->threshold = val;
	spin_unlock_irqrestore(&s->lock, flags);
	return count;
}

static ssize_t mode_store(struct device *dev, struct device_attribute *attr,
			  const char *buf, size_t count)
{
	struct acme_sensor *s = dev_get_drvdata(dev);
	u8 val;
	int ret;

	ret = kstrtou8(buf, 0, &val);
	if (ret)
		return ret;

	mutex_lock(&s->io_lock);
	mutex_lock(&s->cfg_lock);
	ret = i2c_smbus_write_byte_data(s->client, ACME_REG_MODE, val);
	if (!ret)
		s->mode = val;
	mutex_unlock(&s->cfg_lock);
	mutex_unlock(&s->io_lock);

	return ret ? ret : count;
}

static ssize_t alerts_show(struct device *dev, struct device_attribute *attr,
			   char *buf)
{
	struct acme_sensor *s = dev_get_drvdata(dev);
	unsigned long flags, alerts;

	spin_lock_irqsave(&s->lock, flags);
	alerts = s->alerts;
	spin_unlock_irqrestore(&s->lock, flags);
	return sysfs_emit(buf, "%lu\n", alerts);
}

static ssize_t alerts_store(struct device *dev, struct device_attribute *attr,
			    const char *buf, size_t count)
{
	struct acme_sensor *s = dev_get_drvdata(dev);
	unsigned long flags;

	if (!sysfs_streq(buf, "0"))
		return -EINVAL;
	spin_lock_irqsave(&s->lock, flags);
	s->alerts = 0;
	spin_unlock_irqrestore(&s->lock, flags);
	return count;
}

static DEVICE_ATTR_RW(threshold);
static DEVICE_ATTR_WO(mode);
static DEVICE_ATTR_RW(alerts);

static struct attribute *acme_attrs[] = {
	&dev_attr_threshold.attr,
	&dev_attr_mode.attr,
	&dev_attr_alerts.attr,
	NULL
};
ATTRIBUTE_GROUPS(acme);

static int acme_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct acme_sensor *s;
	struct device_node *np;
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

	s->label = devm_kasprintf(dev, GFP_KERNEL, "acme-%s", dev_name(dev));
	if (!s->label)
		return -ENOMEM;

	INIT_WORK(&s->alert_work, acme_alert_work);
	/* Registered before the IRQ so it runs after the IRQ is freed. */
	ret = devm_add_action_or_reset(dev, acme_cancel_alert_work, s);
	if (ret)
		return ret;
	s->alert_buf = devm_kmalloc(dev, ACME_ALERT_BUF_LEN, GFP_KERNEL);
	if (!s->alert_buf)
		return -ENOMEM;

	np = of_get_child_by_name(dev->of_node, "alert");
	if (np) {
		of_property_read_u32(np, "acme,hysteresis", &s->hysteresis);
		of_node_put(np);
	}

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
		.dev_groups = acme_groups,
	},
	.probe = acme_probe,
	.remove = acme_remove,
};
module_i2c_driver(acme_driver);

MODULE_DESCRIPTION("ACME I2C environmental sensor");
MODULE_LICENSE("GPL");

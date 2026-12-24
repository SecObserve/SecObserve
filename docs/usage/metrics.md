# Metrics

Metrics about observations are shown in 2 places:

* On the dashboard a user can see the aggregated metrics of the observations for all products they have access to.
* On the *Metrics* tab of a product a user can see the metrics for the observations of that product.

The range of the timeline can be changed in the chart and is saved as the user setting *Metrics timespan*.

![Metrics](../assets/images/screenshot_dashboard.png)

Metrics are calculated in an asychronous task. Per default the task is scheduled to run every 5 minutes. This default can be changed by administrators via the [Settings](../getting_started/configuration.md#administration-in-secobserve).

# Notifications

SecObserve notifies about events that happen to observations, products and the system itself. There are two groups of notifications, which are configured independently of each other:

* **Shared notifications** are configured by an administrator or a product owner and are sent to shared destinations: a list of email addresses, a Microsoft Teams channel or a Slack channel. Everybody who can read that mailbox or channel gets the notification.
* **User specific notifications** are configured by each user for themselves and are sent to that user only, via email, Microsoft Teams or Slack.

This page describes *which* events are notified and *who* receives them. How the delivery to email, Microsoft Teams and Slack is set up is described in [Notification channels](../integrations/notifications.md).

## Which events are notified

| Event | Shared channels | User specific | Configured in |
|-------|-----------------|:----------:|---------------|
| A new observation has been stored, or an observation has changed | Email, MS Teams, Slack | :material-check: | [Notifications for observations](#notifications-for-observations) |
| An observation fell out of the notifications | Email, MS Teams, Slack | :material-check: | [Notifications for observations](#notifications-for-observations) |
| A new observation title has been stored, or data of an observation with this title has changed | Email, MS Teams, Slack | — | [Notifications for observation titles](#notifications-for-observation-titles) |
| The [security gate](security_gates.md) of a product has changed | Email, MS Teams, Slack | :material-check: | [Notifications for security gates](#notifications-for-security-gates) |
| An observation has been set to the status `In review` | — | :material-check: | [User specific notifications](#user-specific-notifications) |
| An assessment needs approval | — | :material-check: | [User specific notifications](#user-specific-notifications) |
| An assessment has been approved or rejected | — | :material-check: | [User specific notifications](#user-specific-notifications) |
| A product rule needs approval | — | :material-check: | [User specific notifications](#user-specific-notifications) |
| A product rule has been approved or rejected | — | :material-check: | [User specific notifications](#user-specific-notifications) |
| An exception occurred while processing a request | Email, MS Teams, Slack | — | [Notifications for exceptions](../integrations/notifications.md#notifications-for-exceptions) |
| An exception occurred in a background task | Email, MS Teams, Slack | — | [Notifications for exceptions](../integrations/notifications.md#notifications-for-exceptions) |


## Shared notifications

These notifications are configured by an administrator or a product owner, either in the settings of a product and its product group or globally in the [Settings](../getting_started/configuration.md#administration-in-secobserve). The recipients do not decide themselves whether they get them. How the shared destinations are set up is described in [Notification channels](../integrations/notifications.md).

### Notifications for observations

To send notifications for new or changed observations, it must be specified in the settings of the product or the product group, which observations will be notified. There are 3 attributes available:

| Attribute | Description |
|-----------|-------------|
| **Minimum severity** | A notification is sent when the observation has at least this severity. Example: if the minimum severity is `High`, there will be notifications for all observations with severity `Critical` or `High`. |
| **Statuses** | A list of statuses the observation must have to be notified. If this field is empty, notifications are sent for the 3 active statuses `Open`, `Affected` and `In review`. |
| **Minimum priority** | A notification is sent when the observation has at least this priority. Example: if the minimum priority is `3`, there will be notifications for all observations with priorities `1`, `2` or `3`. |

!!! warning

    **At least one of the 3 attributes has to be set**, otherwise no notifications for observations are sent at all. Leaving all of them empty switches the notifications off, it does not fall back to the 3 active statuses.

If an attribute is not set for the product, the value of its product group is used, see [Product groups](product_groups.md).

An observation is only notified again when its severity, status or priority has actually changed since the last notification, so that repeated imports of the same observation do not repeat the notification. When an observation that has been notified before does not match the attributes anymore, a last notification is sent that the observation *fell out of the notifications*.

### Notifications for security gates

A notification is sent when the [security gate](security_gates.md) of a product changes, either from passed to failed or the other way round. There is nothing to configure for it: as soon as an email address, a Microsoft Teams webhook or a Slack webhook is set for the product or its product group, the notification is sent to that destination. Users that have switched on **Security gate changed** in their [user specific notifications](#user-specific-notifications) are notified as well.

### Notifications for observation titles

Notifications for observation titles are an aggregation of notifications, by grouping observations with the same title. They are not configured per product, but globally in the [Settings](../getting_started/configuration.md#administration-in-secobserve), because their purpose is to see a vulnerability appearing across all products. There are 4 attributes available:

| Attribute | Setting |
|-----------|---------|
| **Minimum severity** | `Minimum severity for observation title notifications` |
| **Statuses** | `Statuses for observation title notifications` |
| **Minimum priority** | `Minimum priority for observation title notifications` |
| **Parser type** | `Parser type for observation title notifications`: a notification is sent when the parser used for this observation has the specified type. |

The first 3 attributes work in the same way as for [notifications for observations](#notifications-for-observations), including the rule that at least one of the 4 attributes has to be set for any notification to be sent.

A title is only notified again when the severity, status or priority of an observation with this title has changed since the last notification. Unlike for observations, there is no notification when a title falls out of the notifications.

## User specific notifications

Every user can decide for themselves which events they want to be notified about, per product and per product group, and through which channels they want to receive them.

### The channels

Unlike the shared notifications, which are configured by an administrator or a product owner, the channels for user specific notifications are maintained by each user in *User menu → Settings → Notifications*. Three channels are available, each with its own switch:

| Channel | What has to be set |
|---------|--------------------|
| **Email** | The email address of the user. Switched on by default. |
| **MS Teams** | A [Microsoft Teams webhook](../integrations/notifications.md#microsoft-teams) of the user, for example for a private channel. Switched off by default. |
| **Slack** | A [Slack webhook](../integrations/notifications.md#slack) of the user. Switched off by default. |

A channel can only be activated when its email address or webhook URL is set, and a notification is sent to every channel that is active. If a webhook of a user is the same as the shared webhook of the product, the notification is sent only once. The `>> Test` button next to a webhook sends a test notification, to check the webhook before relying on it.

Users cannot change their email address themselves, it is read-only in their settings. It is set by an administrator or, for users that log in via [OIDC](../integrations/oidc_authentication.md), provided by the identity provider. An administrator can set it for OIDC users if the identity provider does not provide an email address.

### The settings

| Setting | Event | Additional condition |
|---------|-------|----------------------|
| **Security gate changed** | The security gate of the product has changed | — |
| **Observation new or changed** | An observation has been created or changed, or has fallen out of the notifications | The observation must match the [notification settings of the product](#notifications-for-observations) |
| **Observation to be reviewed** | An observation has been set to the status `In review` | The user needs the permission to assess observations |
| **Assessment to be reviewed** | An [assessment](assess_observations.md) has been created that needs approval | The user needs the permission to approve assessments and is not the author of the assessment |
| **Assessment approval receipt** | An assessment has been approved or rejected | Only the author of the assessment is notified |
| **Product rule to be reviewed** | A product [rule](rule_engine.md) has been created or changed and needs approval | The user needs the permission to approve product rules and is not the author of the rule |
| **Product rule approval receipt** | A product rule has been approved or rejected | Only the author of the rule is notified |
| **Added as member** | Someone else has added the user as member to the product or product group | Only sent by email, the email channel of the user has to be active. It can only be set in the default settings, because a product or product group can only be overridden after the user has been added to it. |

Independent of these settings, users get an email when someone adds them as member to a product or product group, if their email channel is active.

All settings are switched off by default, so a user who never changes them is never notified.
The only exception is **Added as member**: an administrator can switch on `Email all users who are added as members` in the [settings](../getting_started/configuration.md#notifications), then every user with an active email channel gets this email, whatever their own settings are.

### Where the settings are made

| Where | What it does |
|-------|--------------|
| User menu → *Settings* → *Notifications* | The default settings of the user, used for all products and product groups the user has not overridden. |
| **Product group** → *Notifications* tab | Overrides the default settings for this product group and all its products. |
| **Product** → *Notifications* tab | Overrides the settings of the product group, or the default settings if the product has no product group. |

The settings are inherited from top to bottom: a product uses the settings of its product group if the user has overridden them there, otherwise the default settings of the user. Each level shows the settings it inherits next to its own settings, and the switch **Override ...** decides which of them is used. When the override is switched on, the settings are created with the values that are currently inherited, so switching it on never changes what is notified. When it is switched off again, the settings of the level are deleted and the inherited settings are used again.

### Who is notified

A user is only notified for a product if all of the following are true:

* The setting for the event is switched on for this product, after the inheritance described above has been applied.
* The user is a member of the product or of its product group, either directly or through an [authorization group](users_permissions.md).
* The user is active and has at least one [active channel](#the-channels), otherwise there is no way to reach them.
* The user has the permission required for the event, if there is one.

If a channel of the user is one of the shared destinations of the product or its product group as well, the notification is sent only once through that channel.

## Notifications in the user interface

Shared notifications are also stored in the database and can be viewed in the user interface. The menu entry **Notifications** shows how many notifications the user has not viewed yet, and notifications can be marked as viewed individually or for a selection of entries.

* **Regular users** can view notifications of the types `Security gate`, `Task`, `Observation` and `Observation title` for all products where they are a member of the product or its product group, either directly or through an authorization group.
* **Administrators** can view all notifications, including the type `Exception`.

![UI notifications](../assets/images/screenshot_notifications.png)

When a notification is deleted, it is removed from the database and won't be visible anymore for all users.

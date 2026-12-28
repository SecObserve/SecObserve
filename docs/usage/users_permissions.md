# Users, groups and permissions

## Users

![Sign In](../assets/images/screenshot_sign_in.png){ width="40%" style="display: block; margin: 0 auto" }

SecObserve supports two types of users:

* **Internally managed users**: You need a username and password given by a SecObserve administrator and use the `SIGN IN WITH USER` button.
* **Users managed in a directory:** The button `ENTERPRISE SIGN` will redirect you to login page of your users directory, if [OpenID Connect](../integrations/oidc_authentication.md) is configured.

Users have specified permissions depending on their type and role in a product.

## User types

The user type can be set by flags in the user administration:

* **Superusers** are the administrators of the system.
* **External users** do not belong to the organization, e.g. customers or partners.
* **Internal users** are all users who are not superusers or external users.
* **Service accounts** are users for automation, see [Service accounts](#service-accounts).

When a user logs in with an OIDC account for the first time, it can be automatically determined whether it is an internal or external user by their email address. The parameter `Internal users` in the [Settings](../getting_started/configuration.md#administration-in-secobserve) takes a comma-separated list of email of regular expression. If one regular expression matches the email address of the user, the user is considered an internal user. If no regular expression matches, the user is considered an external user.

There are some general permissions based on the user's type:

|                             | Internal | External | Superuser |
|-----------------------------|:--------:|:--------:|:---------:|
| Create Product Groups       | X        | -        | X         |
| Create Product              | X        | -        | X         |
|                             |          |          |           |
| View General Rules          | X        | X        | X         |
| Create General Rules        | - ^3)^   | -        | X         |
| Edit General Rules          | - ^3)^   | -        | X         |
| Evaluate General Rules      | - ^3)^   | -        | X         |
| Delete General Rules        | - ^3)^   | -        | X         |
|                             |          |          |           |
| Change own password ^1)^    | X        | X        | X         |
| Change all passwords  ^1)^  | -        | -        | X         |
| Manage users                | -        | -        | X         |
| Create authorization groups | X        | -        | X         |
| Manage authorization groups | X ^2)^   | X ^2)^   | X         |
|                             |          |          |           |
| Import VEX documents        | - ^3)^   | -        | X         |
| Manage VEX counters         | - ^3)^   | -        | X         |
| Manage global webhooks      | -        | -        | X         |
|                             |          |          |           |
| Manage Settings             | -        | -        | X         |
| Monitor background tasks    | - ^3)^   | -        | X         |
| Run periodic tasks          | - ^3)^   | -        | X         |
| Reset JWT secret            | -        | -        | X         |

**^1)^** Not for OIDC users and service accounts

**^2)^** Only if the user is a manager of the authorization group

**^3)^** Unless a superuser has given the user an [instance permission](#instance-permissions)

## Instance permissions

Superusers can delegate some of their tasks to other users with instance permissions. An instance permission gives a user or an [authorization group](#authorization-groups) a role for one area of the whole SecObserve instance:

| Area                       | Reader                                       | Maintainer                                                |
|----------------------------|----------------------------------------------|-----------------------------------------------------------|
| Background tasks           | View statistics and periodic task history   | Also run periodic tasks                                   |
| General Rules              | - ^1)^                                       | Create, edit, approve, simulate, evaluate and delete General Rules |
| VEX documents and counters | View imported VEX documents                  | Import and delete VEX documents, manage VEX counters |

**^1)^** All users can view General Rules and VEX counters anyway, so there is no *Reader* role for General Rules.

* Only superusers manage instance permissions, in the section *Instance Permissions* of a user or an authorization group.
* Only superusers can change or delete an authorization group that has instance permissions, or change its members; the group's managers cannot.
* Users see their own instance permissions on their user page and the instance permissions of their authorization groups on the page of the authorization group.
* The list of users shows which users have instance permissions of their own and can be filtered by it.
* A user or an authorization group can have one role per area. A user gets the permissions of all their roles, their own and those of their authorization groups.
* External users cannot have instance permissions. A user with instance permissions cannot be made external until they are removed. External members of an authorization group don't get its instance permissions.
* Superusers have all instance permissions.
* General Rules and imported VEX documents change observations of **all** products, including products the user is not a member of. Only give *Maintainer* for these areas to users who are trusted with that. If an authorization group is mapped to an OIDC group, everybody who can change the members of that group in the user directory controls who gets its instance permissions.
* A user sees changed instance permissions in the user interface within 5 minutes, when the browser window gets the focus again or after reloading the page.


## Service accounts

* Superusers create a service account by switching on "Service account" when creating a user.
* The flag cannot be changed after the user has been created.
* A service account has no password and cannot sign in with OIDC, it only uses API tokens.
* Superusers create and revoke the API tokens of a service account, see [User API token](../integrations/rest_api.md#user-api-token).
* A service account can get an instance role: one role (Reader, Upload, Writer or Maintainer) on every product and product group, including those created later.
* The Upload instance role can import observations into every product, but it does not show the data of the products.
* Roles from memberships still count, the highest role wins.
* Owner is not available as instance role.
* Only service accounts can have an instance role.
* A Maintainer instance role can also configure the designated approvers of every product, like a Maintainer of that product.
* The instance role does not cover data without a product (general rules, imported VEX documents, VEX counters, global webhooks) and settings. Global webhooks and settings stay with superusers, the others need an [instance permission](#instance-permissions). It does not make the service account a member of the products, e.g. it receives no product notifications.
* Otherwise a service account behaves like any other user: it is internal or external, can be a superuser if needed, and can be a member of products, product groups and authorization groups.

## Authorization groups

Authorization groups are used to manage permissions for multiple users at once. Users can be added to authorization groups and the groups can be assigned to products. This way, permissions can be managed centrally for multiple users.

Authorization groups can be mapped to OIDC group claims. If the OICD token includes a group claim (see [OpenID Connect authentication](../integrations/oidc_authentication.md)), the user will automatically be added to the authorization group, where an entry of the group claim matches the attribute `oidc_group`. If the users will be removed from the group in the user directory, the user will be removed from the authorization group automatically as well.


## Roles and permissions

![Product Members](../assets/images/screenshot_product_members.png)

While superusers have permission to view and edit all data, internal and external users must be either a user member or member of an authorization group with a specific role to access the product and its data. User members and authorization group members of a product group have access to all products of that group with their respective role.

|                          | Reader | Writer | Maintainer | Owner | Upload |
|--------------------------|:------:|:------:|:----------:|:-----:|:------:|
| View Product Group       | X      | X      | X          | X     | -      |
| Edit Product Group       | -      | -      | X          | X     | -      |
| Delete Product Group     | -      | -      | -          | X     | -      |
|                          |        |        |            |       |        |
| View Product             | X      | X      | X          | X     | -      |
| Import Observations      | -      | X      | X          | X     | X      |
| Edit Product             | -      | -      | X          | X     | -      |
| Delete Product           | -      | -      | -          | X     | -      |
| Add Product to Product Group ^4)^ | -      | -      | -          | X     | -      |
| View Product Audit Trail ^5)^ | -      | -      | X          | X     | -      |
|                          |        |        |            |       |        |
| View Observation         | X      | X      | X          | X     | -      |
| Create Observation       | -      | X      | X          | X     | -      |
| Edit Observation ^1)^    | -      | X      | X          | X     | -      |
| Assess Observation       | -      | X      | X          | X     | -      |
| Delete Observation       | -      | -      | -          | X     | -      |
|                          |        |        |            |       |        |
| View Product Rules       | X      | X      | X          | X     | -      |
| Create Product Rules     | -      | -      | X          | X     | -      |
| Edit Product Rules       | -      | -      | X          | X     | -      |
| Apply Rules to Product   | -      | -      | X          | X     | -      |
| Delete Product Rules     | -      | -      | X          | X     | -      |
|                          |        |        |            |       |        |
| View API Configuration   | X      | X      | X          | X     | -      |
| Create API Configuration | -      | -      | X          | X     | -      |
| Edit API Configuration   | -      | -      | X          | X     | -      |
| Delete API Configuration | -      | -      | X          | X     | -      |
|                          |        |        |            |       |        |
| View User Member         | X      | X      | X          | X     | -      |
| Create User Member       | -      | -      | X ^2)^     | X     | -      |
| Edit User Member         | -      | -      | X ^2)^     | X     | -      |
| Delete User Member       | -      | -      | X ^2)^     | X     | -      |
|                          |        |        |            |       |        |
| View Authorization Group Member   | X      | X      | X          | X     | -      |
| Create Authorization Group Member | -      | -      | X ^2)^     | X     | -      |
| Edit Authorization Group Member   | -      | -      | X ^2)^     | X     | -      |
| Delete Authorization Group Member | -      | -      | X ^2)^     | X     | -      |
|                          |        |        |            |       |        |
| View VEX                 | X      | X      | X          | X     | -      |
| Create VEX ^3)^          | -      | -      | X          | X     | -      |
| Edit VEX ^3)^            | -      | -      | X          | X     | -      |
| Delete VEX^3)^           | -      | -      | X          | X     | -      |
|                          |        |        |            |       |        |
| View Crypto Assets       | X      | X      | X          | X     | -      |
| Delete Crypto Assets     | -      | -      | X          | X     | -      |

**^1)^** Only manually created observations can be edited

**^2)^** Maintainers are not allowed to manipulate Owners of that product

**^3)^** Only for VEX documents (CSAF or OpenVEX) linked to a product. For VEX documents without a product, the user who created the VEX document is the owner of the document and can perform all actions on it.

**^4)^** Additionally, the user needs the permission to edit the product group

**^5)^** This includes the list and the download of [Uploaded files](uploaded_files.md). Superusers can also see the audit trail and the uploaded files of deleted products, see [Audit trail](audit_trail.md).


## Invitations

Invitations are disabled by default. An administrator can enable them with the feature flag `FEATURE_EMAIL_INVITATIONS` in the [Settings](../getting_started/configuration.md#administration-in-secobserve). Sending the invitation emails needs a configured email server. While the feature is disabled, open invitations don't grant any membership.

`Maintainer` and `Owner` of a product or product group can invite a person by email address in *Members → Invitations*, together with the role the person gets. Only an `Owner` can invite another `Owner`. Only `Maintainer` and `Owner` see the invitations.

* If a user with this email address exists already, the user becomes a member right away and gets the email that they have been added.
* Otherwise SecObserve sends an invitation email. The person becomes a member at the first login with OpenID Connect, or when an administrator creates a user with this email address. Without OpenID Connect, an administrator has to create the user.

An invitation is valid for 7 days. Pending invitations can be sent again or revoked, the nightly [housekeeping](branches.md#housekeeping) task marks expired invitations. An invitation is not accepted when the identity provider marks the email address as not verified (`email_verified` is `false`).

## Management of users and authorization groups

Users and authorization groups can be managed by superusers in the Access Control administration:

![Settings / Access Control](../assets/images/screenshot_settings_access_control.png)

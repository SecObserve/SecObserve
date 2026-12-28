# Exports and reports

Lists of SecObserve can be exported to Excel or CSV files. An export of Observations, License Components or Crypto Assets can be saved as a report, to run the same export again later and to share it with other users.

Times are in the time zone of the server, see [`TIME_ZONE`](../getting_started/configuration.md#backend).

## Export

### Product or Product Group

When showing a Product or a Product Group, there is an `Export` button. It opens a menu with these entries:

![Export](../assets/images/screenshot_export.png)

* `Current selection / Excel` and `Current selection / CSV` export the Observations of the list with its filters and its sort order. `Current selection / Pivot Table` shows them in a pivot table. `Current selection / Save as report` saves the export as a [report](#reports). These entries are shown when the *Observations* tab is open.
* `Active observations` exports the Observations with the status `Open`, `Affected` or `In review`, `All observations` exports all Observations.
* `Metrics` exports the metrics of the Product or Product Group, see [Metrics](metrics.md).
* `CodeCharta metrics` exports metrics for [CodeCharta](../integrations/codecharta.md). It is only shown for Products.
* `All licenses` exports all License Components, when [license management](license_management.md) is used. When the *Licenses / Components* tab is open, `Current selection / Save as report` saves the export of the License Components of the list as a [report](#reports).
* `All crypto assets` exports all [Crypto Assets](crypto_assets.md) of the Product. When the *Crypto Assets* tab is open, `Current selection / Save as report` saves the export of the Crypto Assets of the list as a [report](#reports).

### Lists in the main menu

* The `Export` menu of the Observations list exports the list with its filters and its sort order to Excel or CSV, shows it in a pivot table or saves it as a [report](#reports).
* The `Export` menu of the Components list exports the list with its filters and its sort order to Excel or CSV.
* The `Export` menu of the Crypto Assets list exports the list with its filters and its sort order to Excel or CSV or saves it as a [report](#reports).

### Columns

The columns of the exports of Observations, License Components and Crypto Assets are sorted alphabetically by their header. A report can [select the columns](#select-the-columns) and their order.

## Reports

A report is a saved export of the list of Observations, License Components or Crypto Assets. It keeps the filters and the sort order of the list, the selected columns and the format of the file, either Excel or CSV. Running the report exports the current data with these settings, so the same export doesn't have to be set up again and again.

### Create a report

Reports are created from a list, with the filters and the sort order that are set in the list:

* **Observations** and **Crypto Assets**: The `Export` menu of the Observations list and of the Crypto Assets list from the main menu has the entry `Save as report`.
* **Product or Product Group**: The `Export` menu shows the entry `Current selection / Save as report` when the *Observations* tab, the *Licenses / Components* tab or the *Crypto Assets* tab is open.

The entry opens a form to create the report:

* **Name**: Must be unique among the reports of the user. The name of the downloaded file is derived from it.
* **Entity**: `Observations`, `License components` or `Crypto assets`, taken from the list.
* **Format**: `Excel` or `CSV`.
* **Filters** and **Sort order**: Taken from the list, they cannot be changed in the form.
* **Columns**: The columns of the export and their order, see [below](#select-the-columns).
* **Shared with users** and **Shared with authorization groups**: See [Share a report](#share-a-report).

Date filters with the presets `Today`, `Last 7 days`, `Last 30 days`, `Last 90 days` and `Last year` stay relative. They are computed each time the report runs, e.g. a report with `Last 30 days` always exports the data of the 30 days before the run. A custom date range is stored with fixed dates.

### Select the columns

The columns are selected with two lists: *Available columns* on the left and *Selected columns* on the right. The search field above the available columns filters them by their name.

* A click selects a column, `Ctrl+click` (`Cmd+click` on macOS) adds or removes a column to or from the selection and `Shift+click` selects all columns from the last clicked one.
* The buttons between the lists add the selected columns, add all available columns, remove the selected columns or remove all columns. A double click on a column moves it to the other list.
* The buttons on the right move the selected columns up, down, to the top or to the bottom.
* `Copy columns from report` takes the columns of another report of the same entity. It is shown when such a report with selected columns exists.

All columns are exported when no column is selected.

### Run a report

The entry `Reports` in the main menu lists the reports of the user and the reports shared with them. The list can be filtered by **Name**, **Entity**, **Format**, **Shared** and **Shared by**. Clicking on a report shows its details.

The `Run` button, in the list and on the page of the report, exports the data and downloads the file. The export contains only the data the user who runs the report is permitted to see. The Excel file has a formatted header row that stays visible when scrolling and an auto filter for all columns.

### Show the list of a report

The `Show list` button, in the list and on the page of the report, opens the list with the filters and the sort order of the report:

* **Observations**: The *Observations* tab of the Product or Product Group in the filters, otherwise the Observations list from the main menu.
* **License components**: The *Licenses / Components* tab of the Product.
* **Crypto assets**: The *Crypto Assets* tab of the Product in the filters, otherwise the Crypto Assets list from the main menu.

A report that was saved from a list in the main menu with filters the Product does not have, e.g. the name of a branch, opens the list from the main menu.

The filters of the report replace the filters that were last used in that list. Changing the filters in the list does not change the report.

### Change or delete a report

Only the owner of a report can change or delete it, with the `Edit` button on the page of the report. The name, the format, the columns and the sharing can be changed. The entity, the filters and the sort order are fixed. A report with other filters has to be saved from the list again.

### Share a report

A report can be shared with other users and with authorization groups. The users and the members of the authorization groups see the report in their list of reports, together with the name of the owner in **Shared by**. They can show and run the report, but they cannot change or delete it.

When the filters contain a Product or a Product Group, a report can only be shared with users and authorization groups that have the permission to view this Product or Product Group. Only those are offered in the form.

A filter for an object the user is not permitted to see is shown as `Not found or no permission`, e.g. when a user has lost the permission for the Product of a shared report. Running such a report fails for this user.

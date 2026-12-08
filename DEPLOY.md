# Free hosted testing on Render

[Deploy to Render](https://render.com/deploy?repo=https://github.com/prasad217/SR_Complete_config)

Sign in to Render, select the Free instance and create the Blueprint. It builds the included Dockerfile. After deployment, open the service URL. No website password is required.

The hosted adapter requires HTTPS and keeps tenant credentials in server memory. Connect with an authorized credential and verify the target company. In **Connection**, select **Allow live changes in this session**. Review the destination and the request, then enter the confirmation word to send each supported write. Chat prepares the same review. Live changes are off for new sessions and after reconnecting.

SmartRecruiters applies the permissions on your API key or OAuth credential to each request. Question-library creation remains blocked pending a verified API contract. Set `WORKBENCH_READ_ONLY=1` to limit a hosted deployment to reads. Local Ollama and the webhook receiver run separately.

Render's free service sleeps after inactivity and may restart. Connections, chat and in-memory credentials are lost on restart; reconnect as needed. This is a test deployment, not a production service. Free usage has limits; keep the Free plan and review Render's usage controls before adding a payment method. No paid database or disk is configured.

Local usage remains documented in README.md. Run `python3 -m unittest discover -s tests -q` for the offline checks.

## Local configuration workspace

From the project checkout, install the dependencies with `python3 -m pip install -r requirements.txt`, then run:

```bash
python3 server.py --demo-only --read-only --port 18814
```

Open [Configure](http://127.0.0.1:18814/#configure). Create a project and choose **Try sample workbook**. To use a file, upload a synthetic workbook and choose **Compare workbook**. Review the visible tenant, proposed changes, skipped rows and cell sources. Choose **Approve synthetic batch**, **Start approved batch** and **Run batch**. The default files under `.state/` persist the question session signing key and configuration state. Keep both files together if a project must remain accessible after a restart.

For an overwrite exercise, import a JSON snapshot that contains an existing stable ID. For example:

```json
[
  {
    "module": "job_field",
    "key": "synthetic grade",
    "record_id": "synthetic-previous-field",
    "values": {"label": "Previous grade", "category": "job", "visible": false}
  }
]
```

Compare the sample CSV after import. The field gets an update proposal and the option gets a create proposal ordered after the field. The execution report records the verified field ID and version. To recover after a service interruption, open the saved plan and check pending readback. If the write lease is still active, wait for its expiry as shown. Check the result before resuming or recording an unconfirmed effect and stopping.

### Chrome connector

1. Extract `SR_Workbench_Chrome_Connector_v0.1.0.zip` to a folder.
2. In Chrome, open `chrome://extensions`, enable developer mode and choose **Load unpacked**. Select the extracted folder that contains `manifest.json`.
3. Open the extension popup, copy the extension ID, then enter it in **Configure → Chrome connector**. Choose **Pair and discover**.
4. Approve a workbook plan that contains a new synthetic question. Before starting the batch, choose **Test first question in connector**. Its result is independent of the backend simulator. The **Recover connector result** panel can verify a previously issued command ID.

The package permits only loopback Workbench connections. Its Screening and Job-specific adapters exercise packaged fixture records. The archive contains its manifest and executable handlers at the root. Its SHA-256 is `a64a42471e475b9c6e13a9d93b0aac6e52b54ab587f42e5e5b1ac2ea730bcd78`.

### Deployment and rollback

- For a hosted preview build, deploy the selected commit with `WORKBENCH_READ_ONLY=1`. The universal configuration and connector endpoints remain disabled in the hosted entry point. Audit and execution records require the production database and identity controls specified in the architecture.
- Before changing versions, use SQLite's backup interface for both databases or stop the server and copy the databases with their associated state. Preserve the signed-session database and configuration database together. A copied configuration database alone does not retain browser ownership.
- To preview the accepted baseline, create a separate checkout from `baseline/platform-foundation-c37ce5e`. Keep the current checkout and state directory for returning to the implementation. To roll back a hosted preview, select the last known good deployment commit. Restoring app code does not reverse independently verified vendor changes.

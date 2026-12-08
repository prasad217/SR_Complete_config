# Free hosted testing on Render

[Deploy to Render](https://render.com/deploy?repo=https://github.com/prasad217/SR_Complete_config)

Sign in to Render, select the Free instance and create the Blueprint. It builds the included Dockerfile. After deployment, open the service URL. No website password is required.

The hosted adapter requires HTTPS and keeps tenant credentials in server memory. Connect with an authorized credential and verify the target company. In **Connection**, select **Allow live changes in this session**. Review the destination and the request, then enter the confirmation word to send each supported write. Chat prepares the same review. Live changes are off for new sessions and after reconnecting.

SmartRecruiters applies the permissions on your API key or OAuth credential to each request. Question-library creation remains blocked pending a verified API contract. Set `WORKBENCH_READ_ONLY=1` to limit a hosted deployment to reads. Local Ollama and the webhook receiver run separately.

Render's free service sleeps after inactivity and may restart. Connections, chat and in-memory credentials are lost on restart; reconnect as needed. This is a test deployment, not a production service. Free usage has limits; keep the Free plan and review Render's usage controls before adding a payment method. No paid database or disk is configured.

Local usage remains documented in README.md. Run `python3 -m unittest discover -s tests -q` for the offline checks.

## Local configuration workspace

On macOS, open `start_configuration_mac.command` or run it from Terminal in the checkout. The launcher uses the existing dependency bootstrap and starts the demo with tenant writes disabled.

```bash
./start_configuration_mac.command
```

Open [Configure](http://127.0.0.1:18814/#configure). Use the same Chrome profile and loopback address each time to reuse a saved project. Workbench needs both SQLite files in `.state/` to restore its project ownership and execution ledger.

1. Extract the version 0.2.0 connector ZIP. Open `chrome://extensions`, enable Developer mode and choose **Load unpacked**. Select the extracted directory containing `manifest.json`. To retain the extension ID and storage of an existing unpacked connector, update its directory in place and choose **Reload**.
2. Open the extension popup and copy its ID. In **Configure → Chrome connector**, paste the ID and choose **Pair and discover**.
3. Create a project and upload `templates/SR_Workbench_Synthetic_Mixed_Modules.xlsx`. Choose **Compare workbook**, review six questions and two dependent configuration rows, then choose **Approve synthetic batch** and **Start connector batch**.
4. Keep the Workbench tab open while it dispatches commands. Review individual outcomes or choose **Export execution report** for the verified IDs and command receipts.

If a saved legacy plan is Running and every operation is still Pending, open that plan, pair, and choose **Continue through connector**. For an interrupted connector batch, reopen the saved plan and choose **Run batch** to read back the saved command and continue. For a paused or reconciliation-required batch, use **Check pending readback**. The ledger retains uncertain outcomes. The browser or Workbench restart must preserve Chrome storage and both SQLite files.

To test deliberate overwrite, change the synthetic grade label in the sample workbook and compare it in the same project. Workbench proposes an update and preserves the original ID. An imported snapshot describes what Workbench expects to find. The connector still checks its own local fixture state before updating. **Start approved batch** runs the backend simulator and produces separate evidence.

Import a structured synthetic snapshot using `records` and `complete_modules`. Each record contains `module`, `key`, `record_id` and `values`. The planner only proposes creations for an absent record when the corresponding module has complete coverage. Legacy arrays continue to represent complete synthetic snapshots.

### Deployment and rollback

- For a hosted preview build, explicitly select the reviewed commit and set `WORKBENCH_READ_ONLY=1`. The universal configuration and connector endpoints remain disabled in the hosted entry point. Audit and execution records require the production database and identity controls specified in the architecture.
- Before changing versions, use SQLite's backup interface for both databases or stop the server and copy the databases with their associated state. Preserve the signed-session database and configuration database together. A copied configuration database alone does not retain browser ownership.
- To preview the accepted baseline, create a separate checkout from `baseline/platform-foundation-c37ce5e`. Keep the current checkout and state directory for returning to the implementation. To roll back a hosted preview, select the last known good deployment commit. Restoring app code does not reverse independently verified vendor changes.

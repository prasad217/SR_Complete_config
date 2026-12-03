# Free hosted testing on Render

[Deploy to Render](https://render.com/deploy?repo=https://github.com/prasad217/SR_Complete_config)

Sign in to Render, select the Free instance and create the Blueprint. It builds the included Dockerfile. After deployment, open the service URL. Username: `workbench`. Retrieve the generated `WORKBENCH_PASSWORD` from the service's Environment panel; keep it private.

The hosted adapter requires HTTPS and the app password, keeps tenant credentials in server memory, and enforces read-only tenant access. Enter an authorized SmartRecruiters API credential only after signing in. No tenant credentials are included in Git or the deployment configuration. Local Ollama and the webhook receiver are not deployed. Live write-back stays disabled.

Render's free service sleeps after inactivity and may restart. Connections, chat and in-memory credentials are lost on restart; reconnect as needed. This is a test deployment, not a production service. Free usage has limits; keep the Free plan and review Render's usage controls before adding a payment method. No paid database or disk is configured.

Local usage remains documented in README.md. Run `python3 -m unittest discover -s tests -q` for the offline checks.

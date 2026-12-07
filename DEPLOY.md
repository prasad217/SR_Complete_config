# Free hosted testing on Render

[Deploy to Render](https://render.com/deploy?repo=https://github.com/prasad217/SR_Complete_config)

Sign in to Render, select the Free instance and create the Blueprint. It builds the included Dockerfile. After deployment, open the service URL. No website password is required.

The hosted adapter requires HTTPS and keeps tenant credentials in server memory. Connect with an authorized credential and verify the target company. In **Connection**, select **Allow live changes in this session**. Review the destination and the request, then enter the confirmation word to send each supported write. Chat prepares the same review. Live changes are off for new sessions and after reconnecting.

SmartRecruiters applies the permissions on your API key or OAuth credential to each request. Question-library creation remains blocked pending a verified API contract. Set `WORKBENCH_READ_ONLY=1` to limit a hosted deployment to reads. Local Ollama and the webhook receiver run separately.

Render's free service sleeps after inactivity and may restart. Connections, chat and in-memory credentials are lost on restart; reconnect as needed. This is a test deployment, not a production service. Free usage has limits; keep the Free plan and review Render's usage controls before adding a payment method. No paid database or disk is configured.

Local usage remains documented in README.md. Run `python3 -m unittest discover -s tests -q` for the offline checks.

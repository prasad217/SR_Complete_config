# ChatGPT plan usage in SmartRecruiters Workbench

| Question | Finding or implementation status |
| --- | --- |
| Local eligibility | OpenAI documents a preview for open-source apps, personal local projects and selected private apps. Workbench can evaluate the local route. Its source is public, and no tracked license or successful registration establishes that it qualifies as an open-source app. |
| Registration | For the documented local flow, persist an installation host ID and begin an interactive authorization code flow with PKCE, state, nonce and a loopback callback. A new registration returns a user/workspace-bound client ID. Exchange the code with that issued client ID and validate the ID token against OpenAI JWKS and the pending authorization context. |
| Consent | Inference requires the granted plan-usage scope and an eligible account/workspace. Identity alone does not grant usage. Treat a denied scope or account-policy refusal as an unavailable provider. |
| Models and inference | Discover eligible models through `GET /v1/models`. Use `POST /v1/responses` with an input array, `stream: true`, `store: false` and supported request properties. Validate and bound the SSE stream, require a completed event and validate the structured proposal. The implementation tests these calls through a fixture transport. |
| Token protection and renewal | The local runtime should use the OS credential store, bind records to the issued client and identity, refresh using the documented token flow and replace rotated credentials atomically. Keep tokens out of browser JavaScript, the extension, diagnostics and Git. |
| Revocation | Implement disconnect with documented revocation, clear local credentials, and make it possible to manage the app in ChatGPT settings. Reauthenticate on a revoked or invalid grant. |
| Usage limits | The user's eligible plan and current account/workspace policy govern availability. Surface rate-limit and entitlement responses. There is no verified Workbench quota. Keep paid API calls and automatic paid fallback disabled. |
| Hosted and identity | This deployment has no hosted Plan usage approval. Website identity integration is a separate program. The application exposes a registration-required status locally and a program-approval-required status in the hosted edition. |
| License options | MIT and Apache-2.0 are candidate permissive licenses for the code the project has the right to distribute. Apache-2.0 includes explicit patent terms. Determine ownership and check third-party notices before applying any project license. No license was added or changed. |

The gateway accepts a registered transport through its provider interface and reuses proposal validation. A fixture verifies discovery, payload, SSE parsing and denial for a hosted gateway. The live OAuth callback, registration record, protected token store, sign-out and eligible-account run remain outstanding. Built-in guidance and local Ollama are independent of plan registration.

- [OpenAI integration overview](https://developers.openai.com/siwc/token-sharing-open-source)
- [Registration and sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)
- [Accounts, renewal and revocation](https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions)
- [Models and inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)
- [Preview limitations](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)
- [Website sign-in](https://developers.openai.com/siwc/website)

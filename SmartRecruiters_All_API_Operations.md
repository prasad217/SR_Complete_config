# SmartRecruiters API inventory

Verified snapshot: 3 December 2026. 325 operations: 273 current customer operations and 52 partner/legacy reference operations.

Source scope: all 29 specifications in the official Swagger initializer, Notifications from its official overview, and four guide-extracted standard lookups. This is a documentation inventory; tenant access and vendor behavior require testing with your credential.

## Job fields

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PUT | `/configuration/job-properties/{id}/activation` | Activate a job property | Current customer |
| PATCH | `/configuration/job-properties/{id}/values/{valueId}/translations` | Add a job property value's translations | Current customer |
| PATCH | `/configuration/job-properties/{id}/translations` | Add a job property's translations | Current customer |
| POST | `/configuration/job-properties/{id}/values/{valueId}/dependents/{dependentId}/values` | Add job property's dependent value | Current customer |
| PUT | `/configuration/job-properties/{id}/archive-values/{valueId}` | Archive a job property value | Current customer |
| POST | `/configuration/job-properties` | Create a job property | Current customer |
| POST | `/configuration/job-properties/{id}/values` | Create a job property value | Current customer |
| POST | `/configuration/job-properties/{id}/dependents` | Create job property dependents | Current customer |
| DELETE | `/configuration/job-properties/{id}/activation` | Deactivate a job property | Current customer |
| GET | `/configuration/job-properties` | Get a list of available job properties | Current customer |
| GET | `/configuration/job-properties/{id}/values` | Get available job property values | Current customer |
| GET | `/configuration/job-properties/{id}/dependents/{dependentId}/values` | Get dependent job property's values | Current customer |
| GET | `/configuration/job-properties/{id}` | Get job property by id | Current customer |
| GET | `/configuration/job-properties/{id}/values/{valueId}/dependents/{dependentId}/values` | Get job property's dependent values | Current customer |
| GET | `/configuration/job-properties/{id}/dependents` | Get job property's dependents | Current customer |
| DELETE | `/configuration/job-properties/{id}/dependents/{dependentId}` | Remove job property's dependent | Current customer |
| DELETE | `/configuration/job-properties/{id}/values/{valueId}/dependents/{dependentId}/values/{dependentValueId}` | Remove job property's dependent values relationship | Current customer |
| DELETE | `/configuration/job-properties/{id}/archive-values/{valueId}` | Unarchive a job property value | Current customer |
| PATCH | `/configuration/job-properties/{id}` | Update a job property | Current customer |
| PATCH | `/configuration/job-properties/{id}/values/{valueId}` | Update a job property value | Current customer |
| DELETE | `/configuration/job-properties/{id}/values/{valueId}` | Archive a job property value | Deprecated |
| PUT | `/configuration/job-properties/{id}/values/{valueId}` | Unarchive a job property value | Deprecated |

## Jobs

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/jobs` | Create a new job | Current customer |
| GET | `/jobs/{jobId}` | Get content of a job with a given id. | Current customer |
| GET | `/jobs` | Search jobs | Current customer |
| PATCH | `/jobs/{jobId}` | Update a job | Current customer |
| PUT | `/jobs/{jobId}` | Updates job | Current customer |

## Application fields

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/configuration/candidate-properties/{id}/values` | Create candidate property value | Current customer |
| GET | `/configuration/candidate-properties/{id}/values/{valueId}` | Get Candidate Property value by id | Current customer |
| GET | `/configuration/candidate-properties/{id}/values` | Get Candidate Property values | Current customer |
| GET | `/configuration/candidate-properties` | Get a list of available candidate properties | Current customer |
| GET | `/configuration/candidate-properties/{id}` | Get candidate property by id | Current customer |
| DELETE | `/configuration/candidate-properties/{id}/values/{valueId}` | Remove candidate property value | Current customer |
| PUT | `/configuration/candidate-properties/{id}/values/{valueId}` | Update candidate property value label | Current customer |

## Candidate details

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/candidates` | Create a new candidate and assign to a Talent Pool | Current customer |
| DELETE | `/candidates/{id}` | Delete Candidate | Current customer |
| GET | `/candidates/{id}` | Get details of a candidate | Current customer |
| GET | `/candidates` | Search candidates | Current customer |
| PATCH | `/candidates/{id}` | Update candidate personal information | Current customer |

## Offer fields

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/configuration/offer-properties` | Get a list of available offer properties | Current customer |

## Offers

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/offers/{offerId}/documents/{documentId}` | Get a given document in a given sent offer | Current customer |
| GET | `/offers/{offerId}/documents` | Get a list of documents related to sent offer. | Current customer |
| GET | `/candidates/{id}/jobs/{jobId}/offers/{offerId}` | Get candidate's offer | Current customer |
| GET | `/candidates/{id}/jobs/{jobId}/offers` | Get candidate's offers | Current customer |
| GET | `/candidates/{id}/jobs/{jobId}/offers/{offerId}/approvals/latest` | Get latest approval request for candidate's offer | Current customer |
| GET | `/offers` | Search offers | Current customer |

## Users

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PUT | `/user-api/v201804/users/{id}/activation` | Activate a user | Current customer |
| POST | `/user-api/v201804/access-groups/{accessGroupId}/users` | Assign users to access group | Current customer |
| POST | `/user-api/v201804/users` | Create a new user. | Current customer |
| DELETE | `/user-api/v201804/users/{id}/activation` | Deactivate a user | Current customer |
| GET | `/user-api/v201804/users/{id}` | Get details of a user with given id | Current customer |
| GET | `/user-api/v201804/users/me` | Get details of my user | Current customer |
| GET | `/user-api/v201804/access-groups` | List access groups configured in your company | Current customer |
| GET | `/user-api/v201804/system-roles` | List system roles | Current customer |
| GET | `/user-api/v201804/users` | List users of your company | Current customer |
| DELETE | `/user-api/v201804/access-groups/{accessGroupId}/users/{id}` | Remove user from access group | Current customer |
| POST | `/user-api/v201804/users/{id}/reset-password` | Send a password reset email to a user | Current customer |
| POST | `/user-api/v201804/users/{id}/activation-email` | Send an activation email to a user | Current customer |
| PATCH | `/user-api/v201804/users/{id}` | Update a user | Current customer |
| PUT | `/user-api/v201804/users/{id}/avatar` | Update user avatar | Current customer |

## Departments

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/configuration/departments` | Creates department | Current customer |
| GET | `/configuration/departments/{id}` | Get department | Current customer |
| GET | `/configuration/departments` | Get departments | Current customer |

## Locations

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/configuration/predefined-locations` | Create predefined location | Current customer |
| GET | `/configuration/predefined-locations` | Get list of predefined locations | Current customer |
| GET | `/configuration/predefined-locations/{id}` | Get predefined location by id | Current customer |
| DELETE | `/configuration/predefined-locations` | Remove multiple predefined locations | Current customer |
| DELETE | `/configuration/predefined-locations/{id}` | Remove predefined location | Current customer |
| PUT | `/configuration/predefined-locations/{id}` | Update predefined location | Current customer |

## Hiring processes

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/configuration/hiring-processes/{id}` | Get hiring process | Current customer |
| GET | `/configuration/hiring-processes` | Get list of hiring process | Current customer |

## Access groups

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/configuration/access-groups` | Create access group | Current customer |
| DELETE | `/configuration/access-groups/{accessGroupId}` | Delete access group | Current customer |
| GET | `/configuration/access-groups/{accessGroupId}` | Get access group | Current customer |
| GET | `/configuration/access-groups` | List access groups | Current customer |
| PUT | `/configuration/access-groups/{accessGroupId}` | Update access group | Current customer |

## Application field values

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PUT | `/candidates/{id}/jobs/{jobId}/properties` | Add/update candidate properties values | Current customer |
| GET | `/candidates/{id}/jobs/{jobId}/properties` | Get candidate property values for a candidate's job | Current customer |
| PUT | `/candidates/{id}/properties/{propertyId}` | Add/update candidate property value | Deprecated |
| PUT | `/candidates/{id}/jobs/{jobId}/properties/{propertyId}` | Add/update candidate property value | Deprecated |
| GET | `/candidates/{id}/properties` | Get candidate property values for a candidate | Deprecated |

## Application status

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/candidates/{id}/jobs/{jobId}/status/history` | Get candidate's status history for a candidate's job | Current customer |
| PUT | `/candidates/{id}/jobs/{jobId}/status` | Update a candidate's status | Current customer |
| GET | `/candidates/{id}/status/history` | Get candidate's status history | Deprecated |
| PUT | `/candidates/{id}/status` | Update a candidate's status on primary assignment | Deprecated |

## Applications

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/postings/{uuid}/candidates` | Create a New Candidate Application | Current customer |
| GET | `/postings/{uuid}/configuration` | Get application configuration for posting | Current customer |
| GET | `/postings/{uuid}/candidates/{candidateId}/status` | Get candidate status | Current customer |

## Approvals

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/approvals-api/v201910/approvals/{approvalRequestId}/comments` | Add comment to given approval request | Current customer |
| POST | `/approvals-api/v201910/approvals/{approvalRequestId}/approve-decisions` | Approve the approval request by id | Current customer |
| POST | `/approvals-api/v201910/approvals` | Create approval request | Current customer |
| GET | `/approvals-api/v201910/approvals/{approvalRequestId}` | Get approval request by id | Current customer |
| GET | `/approvals-api/v201910/approvals/{approvalRequestId}/comments` | Get comments for given approval request | Current customer |
| GET | `/approvals-api/v201910/approvals` | Get pending approvals requests where you are an approver. | Current customer |
| POST | `/approvals-api/v201910/approvals/{approvalRequestId}/reject-decisions` | Reject the approval request by id | Current customer |

## Assessments

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/assessment-api/v202107/assessment-orders` | Retrieves all assessment orders for specified application | Current customer |

## Audit events

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/audit-api/v201910/audit-events` | List audit events | Current customer |

## Candidate applications

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/jobs/{jobId}/candidates` | Create a new candidate and assign to a job | Current customer |
| DELETE | `/candidates/{id}/jobs/{jobId}` | Delete candidate's application to a job | Current customer |
| GET | `/candidates/{id}/jobs/{jobId}` | Get details of a candidate's application to a job | Current customer |
| PUT | `/candidates/{id}/jobs/{jobId}/source` | Update a candidate's source | Current customer |

## Candidate consent

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/candidates/{id}/consents` | Candidate consent decisions | Current customer |
| POST | `/candidates/consent-requests` | Request consent from multiple candidates | Current customer |
| GET | `/candidates/{id}/consent` | Status of candidate consent | Current customer |

## Candidate files

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/candidates/{id}/jobs/{jobId}/attachments` | Attach file to candidate in context of given job. | Current customer |
| DELETE | `/candidates/attachments/{attachmentId}` | Delete attachment. | Current customer |
| GET | `/candidates/attachments/{attachmentId}` | Get candidate's attachment. | Current customer |
| GET | `/candidates/{id}/attachments` | Get list candidate's attachments. | Current customer |
| GET | `/candidates/{id}/jobs/{jobId}/attachments` | Get list of candidate's attachments in context of given job. | Current customer |
| POST | `/candidates/{id}/attachments` | Attach files to a candidate. | Deprecated |
| GET | `/candidates/{id}/attachments/{attachmentId}` | Get a candidate's attachment. | Deprecated |

## Candidate sources

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/configuration/sources/{sourceType}/values/{sourceValueId}` | Get a candidate source | Current customer |
| GET | `/configuration/sources/{sourceIdentifier}` | Get a candidate source by identifier. | Current customer |
| PUT | `/configuration/sources/recruiters/resolve` | Get recruiter source by name | Current customer |
| GET | `/configuration/sources` | List candidate source types with subtypes | Current customer |
| GET | `/configuration/sources/{sourceType}/values` | List candidate sources | Current customer |

## Candidate tags

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/candidates/{id}/tags` | Add tags to a candidate | Current customer |
| DELETE | `/candidates/{id}/tags` | Delete tags for a candidate | Current customer |
| GET | `/candidates/{id}/tags` | Get tags for a candidate | Current customer |
| PUT | `/candidates/{id}/tags` | Update tags for a candidate | Current customer |

## Candidate-facing status

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/candidate-status-api/status/{applicationUuid}` | Get candidate status | Current customer |

## Career sites

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/configuration/career-sites/{careerSiteId}` | Get details of career site configuration | Current customer |
| GET | `/configuration/career-sites` | List career sites configurations | Current customer |

## Company settings

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/configuration/company` | Get company information | Current customer |
| GET | `/configuration/rejection-reasons` | Get rejection reasons | Current customer |
| GET | `/configuration/withdrawal-reasons` | Get withdrawal reasons | Current customer |

## Country data scopes

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/configuration/countries/custom-scopes` | Create a custom data scope | Current customer |
| DELETE | `/configuration/countries/custom-scopes/{id}` | Delete a custom data scope | Current customer |
| GET | `/configuration/countries/{countryCode}/custom-scopes` | List custom data scopes | Current customer |
| PUT | `/configuration/countries/custom-scopes/{id}` | Replace a custom data scope | Current customer |

## Hiring teams

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/jobs/{jobId}/hiring-team` | Add hiring team member of a job with a given id. | Current customer |
| GET | `/jobs/{jobId}/hiring-team` | Get hiring team of a job with a given id. | Current customer |
| DELETE | `/jobs/{jobId}/hiring-team/{userId}` | Removes hiring team member of a job with a given id. | Current customer |

## Interview templates

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/interview-templates/templates` | Create a interview template. | Current customer |
| GET | `/interview-templates/schedule/preferences/users/{userId}` | Find schedule preferences | Current customer |
| POST | `/interview-templates/job-templates/jobs/{jobId}/search` | Finds job level interview templates by job application IDs | Current customer |
| GET | `/interview-templates/job-templates/job-applications/{applicationId}` | Finds job level interview templates by job application id | Current customer |
| GET | `/interview-templates/job-templates/jobs/{jobId}` | Finds job level interview templates for a job | Current customer |
| GET | `/interview-templates/job-templates/jobs/{jobId}/hiringStages/{hiringStage}` | Finds job level interview templates for job id, hiring step and hiring stage. | Current customer |
| GET | `/interview-templates/templates/{id}` | Get interview template by id. | Current customer |
| GET | `/interview-templates/templates` | Get interview templates for the current company. | Current customer |
| GET | `/interview-templates/managed-steps/jobs/{jobId}` | Get managed hiring process steps for the job. | Current customer |
| PATCH | `/interview-templates/job-templates/{jobInterviewTemplateId}` | Patches job level interview template's interviewers pool. | Current customer |
| DELETE | `/interview-templates/templates/{id}` | Removes interview template. | Current customer |
| PUT | `/interview-templates/job-templates/jobs/{jobId}/hiringStages/{hiringStage}` | Save / replace job level interview templates for job id, hiring step and hiring stage. | Current customer |
| PUT | `/interview-templates/templates/{id}` | Update interview template. | Current customer |
| PUT | `/interview-templates/job-templates/{jobInterviewTemplateId}` | Update job level interview template. | Current customer |
| PUT | `/interview-templates/managed-steps/jobs/{jobId}` | Update managed steps for the job. | Current customer |
| POST | `/interview-templates/interview/templates` | Create interview template. | Deprecated |
| GET | `/interview-templates/interview/templates/job-applications/{applicationId}` | Find interview templates for job application id. | Deprecated |
| GET | `/interview-templates/interview/templates/jobs/{jobId}` | Find interview templates for the job | Deprecated |
| GET | `/interview-templates/interview/templates/{id}` | Get interview template by id. | Deprecated |
| DELETE | `/interview-templates/interview/templates/{id}` | Remove interview template by id. | Deprecated |
| GET | `/interview-templates/interview/templates` | Search for all interview templates. | Deprecated |
| PUT | `/interview-templates/interview/templates/{id}` | Update interview template by id. | Deprecated |
| PATCH | `/interview-templates/interview/templates/job/{jobInterviewTemplateId}` | Update interviewers selection for job interview template. | Deprecated |
| PUT | `/interview-templates/interview/templates/job/{jobInterviewTemplateId}` | Update job interview template. | Deprecated |

## Interviews

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PATCH | `/interviews-api/v201904/interview-types` | Adds interview types to already existing ones | Current customer |
| PUT | `/interviews-api/v201904/interviews/{interviewId}/timeslots/{timeslotId}/candidateStatus` | Changes a candidate's status in given timeslot | Current customer |
| PUT | `/interviews-api/v201904/interviews/{interviewId}/timeslots/{timeslotId}/interviewers/{userId}/status` | Changes a interviewer's status in given timeslot | Current customer |
| PATCH | `/interviews-api/v201904/interviews/{interviewId}/timeslots/{timeslotId}/noshow` | Changes no-show value in a timeslot | Current customer |
| POST | `/interviews-api/v201904/interviews/{interviewId}/timeslots` | Creates a timeslot | Current customer |
| POST | `/interviews-api/v201904/interviews` | Creates an interview | Current customer |
| DELETE | `/interviews-api/v201904/interviews/{interviewId}/timeslots/{timeslotId}` | Deletes a timeslot | Current customer |
| DELETE | `/interviews-api/v201904/interviews/{interviewId}` | Deletes an interview | Current customer |
| PATCH | `/interviews-api/v201904/interviews/{interviewId}/timeslots/{timeslotId}` | Modifies a timeslot | Current customer |
| PATCH | `/interviews-api/v201904/interviews/{interviewId}` | Modifies an interview | Current customer |
| DELETE | `/interviews-api/v201904/interview-types/{interviewType}` | Removes interview type with given name | Current customer |
| GET | `/interviews-api/v201904/interviews` | Retrieves a list of interviews | Current customer |
| GET | `/interviews-api/v201904/interviews/{interviewId}/timeslots/{timeslotId}` | Retrieves a timeslot | Current customer |
| GET | `/interviews-api/v201904/interviews/{interviewId}` | Retrieves an interview | Current customer |
| GET | `/interviews-api/v201904/interview-types` | Retrieves interview types | Current customer |
| PUT | `/interviews-api/v201904/interviews/{interviewId}/candidate/status` | Changes a candidate's status. | Deprecated |

## Job ads

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/jobs/{jobId}/jobads` | Create a new job ad | Current customer |
| GET | `/jobs/{jobId}/jobads` | Find and list job ads for a given job | Current customer |
| GET | `/jobs/{jobId}/jobads/{jobAdId}` | Get a job ad | Current customer |
| GET | `/jobs/{jobId}/jobads/{jobAdId}/postings` | List publications for a job ad | Current customer |
| POST | `/jobs/{jobId}/jobads/{jobAdId}/postings` | Publishes a job ad | Current customer |
| DELETE | `/jobs/{jobId}/jobads/{jobAdId}/postings` | Unpublish a job ad | Current customer |
| PUT | `/jobs/{jobId}/jobads/{jobAdId}` | Update a job ad | Current customer |

## Job applications

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| DELETE | `/job-applications-api/v202112/job-applications/{jobApplicationId}` | Delete a job application | Current customer |
| GET | `/job-applications-api/v202112/job-applications/{jobApplicationId}` | Get a job application | Current customer |
| GET | `/job-applications-api/v202112/job-applications/{jobApplicationId}/consents` | Get consent decisions | Current customer |
| POST | `/job-applications-api/v202112/job-applications/{jobApplicationId}/consent-request` | Request consent for a job application | Current customer |

## Job approval status

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/jobs/{jobId}/approvals/latest` | Get latest approval request for given job | Current customer |

## Job headcount

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PATCH | `/jobs/{jobId}/headcount` | Update job headcount. | Current customer |

## Job notes

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/jobs/{jobId}/note` | Get note of a job. | Current customer |
| PUT | `/jobs/{jobId}/note` | Update note of a job. | Current customer |

## Job positions

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/jobs/{jobId}/positions` | Create a new position for a job | Current customer |
| DELETE | `/jobs/{jobId}/positions/{positionId}` | Delete position | Current customer |
| GET | `/jobs/{jobId}/positions/{positionId}` | Get a single position | Current customer |
| GET | `/jobs/{jobId}/positions` | Positions for a job | Current customer |
| PUT | `/jobs/{jobId}/positions/{positionId}` | Update position | Current customer |

## Job publishing

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| DELETE | `/jobs/{jobId}/unpublishOn` | Cancel scheduled auto-unpublish for a job | Current customer |
| GET | `/jobs/{jobId}/publication` | Find and list publications for a job | Current customer |
| GET | `/jobs/{jobId}/unpublishOn` | Get scheduled auto-unpublish date for a job | Current customer |
| POST | `/jobs/{jobId}/publication` | Publishes a default job ad | Current customer |
| POST | `/jobs/{jobId}/unpublishOn` | Set scheduled auto-unpublish date for a job | Current customer |
| DELETE | `/jobs/{jobId}/publication` | Unpublishes a job from all sources | Current customer |

## Job status

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/jobs/{jobId}/status/history` | Job status history | Current customer |
| PUT | `/jobs/{jobId}/status` | Updates job status | Current customer |

## Job-ad fields

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/configuration/job-ad-fields` | Get job ad fields configuration | Current customer |
| PUT | `/configuration/job-ad-fields` | Update job ad fields configuration | Current customer |

## Message templates

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/message-templates-api/message-templates` | Create Message Template | Current customer |
| GET | `/message-templates-api/message-templates` | Get Message Templates | Current customer |
| GET | `/message-templates-api/message-templates/{messageTemplateId}` | Get a message template by id. | Current customer |
| DELETE | `/message-templates-api/message-templates/{messageTemplateId}` | Remove a message template by id. | Current customer |
| PUT | `/message-templates-api/message-templates/{messageTemplateId}` | Update Message Template | Current customer |

## Messages

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| DELETE | `/messages/shares/{id}` | Delete a message | Current customer |
| GET | `/messages` | Fetch messages | Current customer |
| POST | `/messages/shares` | Shares new messages on Hireloop with Users, Hiring Teams or Everyone and sends emails. | Current customer |

## Notifications

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PATCH | `/notification-preferences/employee-preferences` | Activate or deactivate employee notification preferences for hiring roles and notification channels in bulk. | Current customer |
| PATCH | `/notification-preferences/global-preferences` | Activate or deactivate global notification preferences for hiring roles and notification channels in bulk. | Current customer |
| GET | `/notification-preferences/notification-types` | Find all supported notification types along with applicable roles and channels they can be delivered. | Current customer |
| GET | `/notification-preferences/global-preferences` | Find global notification preferences. | Current customer |
| GET | `/notification-preferences/employee-preferences/all` | Get list of all employee notifications preferences. | Current customer |
| GET | `/notification-preferences/employee-preferences` | Get list of employee notifications preferences for a specific channel. | Current customer |
| POST | `/notification-preferences/employee-preferences` | Save employee notifications preferences. | Current customer |
| PATCH | `/notification-preferences/employee-preferences/preferences/{preferenceId}` | Update employee notifications preferences. | Current customer |

## Onboarding

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/smartonboard-api/v202205/onboarding-processes/{onboardingProcessId}/assignments` | Returns Assignments associated with a single Onboarding Process | Current customer |
| GET | `/smartonboard-api/v202205/fillable-pdf-form-assignments/{fillablePdfFormAssignmentId}/form-answers` | Returns answers submitted for a single Fillable PDF Form Assignment | Current customer |
| GET | `/smartonboard-api/v202205/web-form-assignments/{webFormAssignmentId}/form-answers` | Returns answers submitted for a single Web Form Assignment | Current customer |
| GET | `/smartonboard-api/v202205/new-hires/{newHireId}` | Returns details for a single New Hire | Current customer |
| GET | `/smartonboard-api/v202205/onboarding-processes/{onboardingProcessId}` | Returns details of a single Onboarding Process | Current customer |
| GET | `/smartonboard-api/v202205/activity-assignments/{activityAssignmentId}/attachments` | Returns list of Attachments submitted for a single Activity Assignment | Current customer |
| GET | `/smartonboard-api/v202205/web-form-assignments/{webFormAssignmentId}/fields-metadata` | Returns metadata for the fields that belong to a single Web Form Assignment | Current customer |
| GET | `/smartonboard-api/v202205/activity-assignments/{activityAssignmentId}/attachments/{attachmentId}` | Returns single Attachment for specific Activity Assignment | Current customer |
| GET | `/smartonboard-api/v202205/onboarding-processes/{onboardingProcessId}/assignments/{assignmentId}` | Returns specific Assignment associated with a single Onboarding Process | Current customer |

## Onboarding status

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/candidates/{id}/jobs/{jobId}/onboardingStatus` | Get Onboarding Status for a candidate associated with given job | Current customer |
| PUT | `/candidates/{id}/jobs/{jobId}/onboardingStatus` | Sets Onboarding Status for a candidate associated with given job | Current customer |
| GET | `/candidates/{id}/onboardingStatus` | Get Onboarding Status for a candidate | Deprecated |
| PUT | `/candidates/{id}/onboardingStatus` | Set Onboarding Status for a candidate | Deprecated |

## Public job postings

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/v1/companies/{companyIdentifier}/postings/{postingId}` | Get posting by posting id or uuid for given company | Current customer |
| GET | `/v1/companies/{companyIdentifier}/departments` | List departments for given company | Current customer |
| GET | `/v1/companies/{companyIdentifier}/postings` | Lists active postings published by given company | Current customer |

## Recruiting events

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/event-management-api/events/{eventId}/sessions/{sessionId}/applicants` | Add applicants from event pool to session | Current customer |
| POST | `/event-management-api/events/{eventId}/applicants` | Add applicants to event pool | Current customer |
| PUT | `/event-management-api/events/{eventId}/sessions/{sessionId}/interviewers` | Add interviewers to event's session | Current customer |
| POST | `/event-management-api/events` | Create event | Current customer |
| DELETE | `/event-management-api/events/{eventId}` | Delete event | Current customer |
| DELETE | `/event-management-api/events/{eventId}/sessions/{sessionId}` | Delete event's session | Current customer |
| GET | `/event-management-api/events/{eventId}/applicants` | Get all applicants (both event-applicants-pool and session-applicants) for specified event | Current customer |
| GET | `/event-management-api/events/applications/{applicationId}` | Get application events | Current customer |
| GET | `/event-management-api/events/candidates/{profileId}` | Get candidate events | Current customer |
| GET | `/event-management-api/events/{eventId}/pool-applicants` | Get event's applicants | Current customer |
| GET | `/event-management-api/events/{eventId}` | Get event's details | Current customer |
| GET | `/event-management-api/events/{eventId}/sessions/{sessionId}` | Get event's session details | Current customer |
| GET | `/event-management-api/events` | Get job's events | Current customer |
| PUT | `/event-management-api/events/{eventId}/sessions/{sessionId}/applicants` | Move applicants from session to session | Current customer |
| DELETE | `/event-management-api/events/{eventId}/sessions/{sessionId}/interviewers` | Remove interviewers from event's session | Current customer |
| PUT | `/event-management-api/events/{eventId}` | Update event | Current customer |

## Reports

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/reporting-api/v201804/reports/{reportId}/files/recent/data` | Download most recent report file | Current customer |
| GET | `/reporting-api/v201804/files/{reportFileId}/data` | Download report file | Current customer |
| POST | `/reporting-api/v201804/reports/{reportId}/files` | Generate ad-hoc report | Current customer |
| GET | `/reporting-api/v201804/reports/{reportId}/files/recent` | Get most recent report file | Current customer |
| GET | `/reporting-api/v201804/reports/{reportId}` | Get report | Current customer |
| GET | `/reporting-api/v201804/files/{reportFileId}` | Get report file | Current customer |
| GET | `/reporting-api/v201804/reports/{reportId}/files` | Get report files | Current customer |
| GET | `/reporting-api/v201804/reports` | Get reports | Current customer |

## Resume parsing

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/candidates/cv/parse` | Parse a resume | Current customer |
| POST | `/candidates/cv` | Parse a resume, create a candidate and assign to a Talent Pool. | Current customer |
| POST | `/jobs/{jobId}/candidates/cv` | Parse a resume, create a candidate and assign to a job. | Current customer |

## Reviews

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/reviews-api/v201910/reviews` | Creates a review | Current customer |
| DELETE | `/reviews-api/v201910/reviews/{reviewId}` | Deletes a review | Current customer |
| GET | `/reviews-api/v201910/reviews/{reviewId}` | Retrieves a review | Current customer |
| GET | `/reviews-api/v201910/jobs/{jobId}/criteria` | Retrieves all criteria for specified job | Current customer |
| GET | `/reviews-api/v201910/reviews` | Retrieves all reviews for specified candidate and job | Current customer |
| PATCH | `/reviews-api/v201910/reviews/{reviewId}` | Updates a review | Current customer |

## Screening answers

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/candidates/{id}/jobs/{jobId}/screening-answers` | Get candidate screening answers for a candidate's job | Current customer |

## Self-scheduling

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| DELETE | `/self-scheduling/self-schedules/{id}` | Cancels self schedule | Current customer |
| POST | `/self-scheduling/self-schedules/{id}/application/{applicationUuid}/interview` | Create a self schedule interview | Current customer |
| POST | `/self-scheduling/automated-self-schedules` | Creates automated self schedule. | Current customer |
| GET | `/self-scheduling/self-schedules/{id}/application/{applicationUuid}/slots` | Get self-schedule slots for application | Current customer |
| GET | `/self-scheduling/self-schedules/{id}` | Gets self schedule by id | Current customer |
| POST | `/self-scheduling/automated-self-schedules/update-invite` | Requests invite update for automated self-schedule | Current customer |
| POST | `/self-scheduling/automated-self-schedules/reschedule` | Requests self reschedule for candidate for automated self-schedule. | Current customer |
| GET | `/self-scheduling/self-schedules/{id}/application/{applicationUuid}` | Retrieve application-related details for a self-scheduling instance | Current customer |
| GET | `/self-scheduling/self-schedules/{id}/application/{applicationUuid}/interview` | Returns self-scheduled interview | Current customer |
| POST | `/self-scheduling/automated-self-schedules/{scheduleType}/application/{applicationUuid}/slots/count/by-role` | Returns the automated schedule available slots count based on interviewers availability and specified date params. | Current customer |
| GET | `/self-scheduling/self-schedules` | Search for a self-scheduling instances | Current customer |
| PUT | `/self-scheduling/self-schedules/{id}/application/{applicationUuid}/interview` | Update a self schedule interview | Current customer |

## Short URLs

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/url-shortener/shorten` | Shorten URL | Current customer |

## Standard job choices

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/v1/typesOfEmployment` | List employment types | Current customer |
| GET | `/v1/levels` | List experience levels | Current customer |
| GET | `/v1/functions` | List functions | Current customer |
| GET | `/v1/industries` | List industries | Current customer |

## Webhooks

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PUT | `/webhooks-api/v201907/subscriptions/{id}/activation` | Activate webhook subscription. | Current customer |
| DELETE | `/webhooks-api/v201907/subscriptions/{id}` | Delete webhook subscription. | Current customer |
| POST | `/webhooks-api/v201907/subscriptions/{id}/secret-key` | Generate a secret key for a webhook subscription. | Current customer |
| GET | `/webhooks-api/v201907/subscriptions/{id}/callbacks-log` | Retrieve callback request details starting from the newest. | Current customer |
| GET | `/webhooks-api/v201907/subscriptions/{id}` | Retrieve single webhook subscription. | Current customer |
| GET | `/webhooks-api/v201907/subscriptions/{id}/secret-key` | Retrieve subscription secret key | Current customer |
| GET | `/webhooks-api/v201907/subscriptions` | Retrieve webhook subscriptions. | Current customer |
| POST | `/webhooks-api/v201907/subscriptions` | Subscribe to a webhook. | Current customer |

## Apps Integrations API

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/apps-integrations/partner-api/integrations` | Enables integration | Partner / callback |

## Assessment Partner API

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/assessment-api/v202010/orders/{orderId}/results/attachment` | add attachment to order | Partner / callback |
| POST | `/assessment-api/v202010/integration/company/{companyId}` | enable the company integration | Partner / callback |
| GET | `/assessment-api/v202010/partner/configuration` | get partner configuration | Partner / callback |
| PUT | `/assessment-api/v202010/partner/configuration` | saves configuration for partner | Partner / callback |
| PATCH | `/assessment-api/v202010/orders/{orderId}/results` | updates package result | Partner / callback |

## Assessment Partner Application

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/oauth/token` | Exchange credentials for an access token | Partner / callback |
| POST | `/packages/orders` | Orders assessment package for candidate | Partner / callback |
| POST | `/packages/inline/orders` | Orders inline assessment package for candidate | Partner / callback |
| DELETE | `/integrations/companies/{companyId}` | Removes integration on partner side | Partner / callback |
| GET | `/packages` | Retrieves a list of packages | Partner / callback |
| GET | `/packages/{assessmentPackageId}` | Retrieves a package by id | Partner / callback |
| GET | `/integration` | Shows consent form on partner side | Partner / callback |

## Feed

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| GET | `/feed/publications` | Get a list of postings | Partner / callback |
| GET | `/feed/publications/{postingId}` | Get posting by id | Partner / callback |
| PUT | `/feed/publications/{postingId}` | Update posting information | Partner / callback |

## Users API (Deprecated)

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| PUT | `/users/{id}/activation` | Activate a user | Deprecated |
| POST | `/users` | Create a new user | Deprecated |
| DELETE | `/users/{id}` | Deactivate a user | Deprecated |
| DELETE | `/users/{id}/activation` | Deactivate a user | Deprecated |
| GET | `/users/{id}` | Get details of a user with given id | Deprecated |
| GET | `/users/me` | Get details of my user | Deprecated |
| GET | `/users` | List users of your company | Deprecated |
| POST | `/users/{id}/activation-email` | Send an activation email to a user | Deprecated |
| PATCH | `/users/{id}` | Update a user | Deprecated |
| PUT | `/users/{id}/avatar` | Update user avatar | Deprecated |

## partners-public-api (deprecated)

| Method | Endpoint | Operation | Availability |
|---|---|---|---|
| POST | `/v1/configs` | Add new config | Deprecated |
| GET | `/v1/configs` | Fetch list of vendor configs | Deprecated |
| GET | `/v1/configs/{configId}` | Get config for vendor | Deprecated |
| GET | `/v1/offers` | Search offers by criteria | Deprecated |
| POST | `/v1/configs/{configId}` | Update config | Deprecated |

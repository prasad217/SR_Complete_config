window.onload = function() {
  window.ui = SwaggerUIBundle({
    urls: [
        {url: 'https://api.smartrecruiters.com/postings/swagger.json', name: "Apply API"},
        {url: 'https://api.smartrecruiters.com/apps-integrations/api-docs', name: "Apps Integrations API"},
        {url: 'https://api.smartrecruiters.com/approvals-api/v201910/api-docs', name: "Approvals API"},
        {url: 'https://api.smartrecruiters.com/assessment-api/v202107/api-docs', name: "Assessments API"},
        {url: 'https://api.smartrecruiters.com/assessment-api/v202107/partner-api-spec', name: "Assessment Partner API"},
        {url: 'https://api.smartrecruiters.com/assessment-api/v202107/partner-app-spec', name: "Assessment Partner Application"},
        {url: 'https://api.smartrecruiters.com/audit-api/v201910/api-docs', name: "Audit API"},
        {url: 'https://api.smartrecruiters.com/candidates/api-docs', name: "Candidates API"},
        {url: 'https://api.smartrecruiters.com/configuration/api-docs', name: "Configuration API"},
        {url: 'https://api.smartrecruiters.com/event-management-api/api-docs', name: "Event Management API"},
        {url: 'https://api.smartrecruiters.com/feed/api-docs', name: "Feed API"},
        {url: 'https://api.smartrecruiters.com/interviews-api/v201904/api-docs', name: "Interview API"},
        {url: 'https://api.smartrecruiters.com/interview-templates/api-docs', name: "Interview Templates API"},
        {url: 'https://api.smartrecruiters.com/jobs/api-docs', name: "Jobs API"},
        {url: 'https://api.smartrecruiters.com/job-applications-api/v202112/api-docs', name: "Job Applications API"},
        {url: 'https://api.smartrecruiters.com/messages/api-docs', name: "Messages API"},
        {url: 'https://api.smartrecruiters.com/message-templates-api/api-docs', name: "Message Templates API"},
        {url: 'https://api.smartrecruiters.com/offers/api-docs', name: "Offers API"},
        {url: 'https://api.smartrecruiters.com/v1/api-docs', name: "Partners Public API (deprecated)"},
        {url: 'https://api.smartrecruiters.com/posting-api/v1/api-docs', name: "Posting API"},
        {url: 'https://api.smartrecruiters.com/reporting-api/v201804/api-docs', name: "Reporting API"},
        {url: 'https://api.smartrecruiters.com/reviews-api/v201910/api-docs', name: "Reviews API"},
        {url: 'https://api.smartrecruiters.com/self-scheduling/api-docs', name: "Self Scheduling API"},
        {url: 'https://api.smartrecruiters.com/smartonboard-api/v202205/api-docs', name: "SmartOnboard API"},
        {url: 'https://api.smartrecruiters.com/user-api/v201804/api-docs', name: "Users API"},
        {url: 'https://api.smartrecruiters.com/users/api-docs', name: "Users API (deprecated)"},
        {url: 'https://api.smartrecruiters.com/url-shortener/api-docs', name: "Url Shortener API"},
        {url: 'https://api.smartrecruiters.com/candidate-status-api/api-docs', name: "Candidate Status API"},
        {url: 'https://api.smartrecruiters.com/webhooks-api/v201907/api-docs', name: "Webhooks API"}
    ],
    dom_id: '#swagger-ui',
    deepLinking: true,
    queryConfigEnabled: true,
    presets: [
      SwaggerUIBundle.presets.apis,
      SwaggerUIStandalonePreset
    ],
    plugins: [
      SwaggerUIBundle.plugins.DownloadUrl
    ],
    layout: "StandaloneLayout"
  });
};

# sales-automation

Salesforce DX project for the sales org's opportunity automation.
Triggers delegate to handler classes; data access goes through the selector
classes. Deployed to sandboxes and production from CI.
Outbound ERP integration goes through `ErpPublisher`, which enqueues
`ErpSyncJob` (callout via the `ERP` named credential; its finalizer records the result in `ERP_Status__c`).

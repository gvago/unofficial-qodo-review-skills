public with sharing class ErpSyncJob implements Queueable, Database.AllowsCallouts {
    public class ErpSyncException extends Exception {}

    private final Set<Id> opportunityIds;

    public ErpSyncJob(Set<Id> opportunityIds) {
        this.opportunityIds = opportunityIds;
    }

    public void execute(QueueableContext context) {
        System.attachFinalizer(new ErpSyncFinalizer(opportunityIds));
        HttpRequest req = new HttpRequest();
        req.setEndpoint('callout:ERP/api/opportunities/sync');
        req.setMethod('POST');
        req.setHeader('Content-Type', 'application/json');
        req.setBody(JSON.serialize(opportunityIds));
        HttpResponse res = new Http().send(req);
        if (res.getStatusCode() >= 300) {
            throw new ErpSyncException('ERP sync failed with status ' + res.getStatusCode());
        }
    }
}

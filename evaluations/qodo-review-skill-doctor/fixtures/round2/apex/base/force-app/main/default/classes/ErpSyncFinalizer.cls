public with sharing class ErpSyncFinalizer implements Finalizer {
    private final Set<Id> opportunityIds;

    public ErpSyncFinalizer(Set<Id> opportunityIds) {
        this.opportunityIds = opportunityIds;
    }

    public void execute(FinalizerContext context) {
        String status = context.getResult() == ParentJobResult.SUCCESS ? 'Synced' : 'Failed';
        List<Opportunity> updates = new List<Opportunity>();
        for (Id opportunityId : opportunityIds) {
            updates.add(new Opportunity(Id = opportunityId, ERP_Status__c = status));
        }
        Database.update(updates, false, AccessLevel.SYSTEM_MODE);
    }
}

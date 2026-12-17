public inherited sharing class ErpPublisher {
    public static Id publishOne(Id opportunityId) {
        return System.enqueueJob(new ErpSyncJob(new Set<Id>{ opportunityId }));
    }

    public static Id publishMany(Set<Id> opportunityIds) {
        return System.enqueueJob(new ErpSyncJob(opportunityIds));
    }
}

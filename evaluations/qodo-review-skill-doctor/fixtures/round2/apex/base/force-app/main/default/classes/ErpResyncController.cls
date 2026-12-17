public with sharing class ErpResyncController {
    @AuraEnabled
    public static Id resync(Id opportunityId) {
        if (!FieldAccess.canUpdate('Opportunity', 'ERP_Status__c')) {
            throw new AuraHandledException('You do not have access to resync this opportunity.');
        }
        return ErpPublisher.publishOne(opportunityId);
    }
}

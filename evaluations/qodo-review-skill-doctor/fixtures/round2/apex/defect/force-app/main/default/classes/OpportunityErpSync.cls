public without sharing class OpportunityErpSync {
    public static void sync(List<Opportunity> wonOpportunities) {
        Map<Id, Account> accounts = new Map<Id, Account>(
            [SELECT Id, AccountNumber FROM Account WITH USER_MODE]
        );
        for (Opportunity opp : wonOpportunities) {
            Account acc = accounts.get(opp.AccountId);
            if (acc == null || String.isBlank(acc.AccountNumber)) {
                continue;
            }
            if (!FieldAccess.canUpdate('Opportunity', 'ERP_Status__c')) {
                continue;
            }
            ErpPublisher.publishOne(opp.Id);
        }
    }

    @AuraEnabled(cacheable=true)
    public static Opportunity getErpStatus(Id opportunityId) {
        return [
            SELECT Id, ERP_Status__c, ERP_Order_Number__c
            FROM Opportunity
            WHERE Id = :opportunityId
        ];
    }
}

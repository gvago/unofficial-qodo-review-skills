public with sharing class OpportunityErpSync {
    public static void sync(List<Opportunity> wonOpportunities) {
        if (!FieldAccess.canUpdate('Opportunity', 'ERP_Status__c')) {
            return;
        }
        Set<Id> accountIds = new Set<Id>();
        for (Opportunity opp : wonOpportunities) {
            if (opp.AccountId != null) {
                accountIds.add(opp.AccountId);
            }
        }
        Map<Id, Account> accounts = new Map<Id, Account>(
            [SELECT Id, AccountNumber FROM Account WHERE Id IN :accountIds WITH USER_MODE]
        );
        Set<Id> toPublish = new Set<Id>();
        for (Opportunity opp : wonOpportunities) {
            Account acc = accounts.get(opp.AccountId);
            if (acc != null && String.isNotBlank(acc.AccountNumber)) {
                toPublish.add(opp.Id);
            }
        }
        if (!toPublish.isEmpty()) {
            ErpPublisher.publishMany(toPublish);
        }
    }

    @AuraEnabled(cacheable=true)
    public static Opportunity getErpStatus(Id opportunityId) {
        return [
            SELECT Id, ERP_Status__c, ERP_Order_Number__c
            FROM Opportunity
            WHERE Id = :opportunityId
            WITH USER_MODE
        ];
    }
}

public with sharing class OpportunityService {
    public static void markAccountsAsCustomers(List<Opportunity> wonOpportunities) {
        Set<Id> accountIds = new Set<Id>();
        for (Opportunity opp : wonOpportunities) {
            if (opp.AccountId != null) {
                accountIds.add(opp.AccountId);
            }
        }
        if (accountIds.isEmpty()) {
            return;
        }
        List<Account> toUpdate = new List<Account>();
        for (Account acc : AccountSelector.selectByIds(accountIds)) {
            if (acc.Customer_Since__c == null) {
                acc.Customer_Since__c = Date.today();
                toUpdate.add(acc);
            }
        }
        if (!toUpdate.isEmpty()) {
            Database.update(toUpdate, AccessLevel.USER_MODE);
        }
    }
}

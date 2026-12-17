public with sharing class OpportunityKickoffService {
    public static void createKickoffTasks(List<Opportunity> wonOpportunities) {
        Id enterpriseRecordTypeId = Schema.SObjectType.Opportunity
            .getRecordTypeInfosByDeveloperName()
            .get('Enterprise')
            .getRecordTypeId();

        List<Opportunity> enterpriseWins = new List<Opportunity>();
        Set<Id> accountIds = new Set<Id>();
        for (Opportunity opp : wonOpportunities) {
            if (opp.RecordTypeId == enterpriseRecordTypeId && opp.AccountId != null) {
                enterpriseWins.add(opp);
                accountIds.add(opp.AccountId);
            }
        }
        if (enterpriseWins.isEmpty()) {
            return;
        }

        Map<Id, Contact> primaryByAccount = new Map<Id, Contact>();
        for (Contact c : ContactSelector.selectPrimaryByAccountIds(accountIds)) {
            if (!primaryByAccount.containsKey(c.AccountId)) {
                primaryByAccount.put(c.AccountId, c);
            }
        }

        List<Task> tasks = new List<Task>();
        for (Opportunity opp : enterpriseWins) {
            Contact primary = primaryByAccount.get(opp.AccountId);
            if (primary != null) {
                tasks.add(new Task(
                    WhoId = primary.Id,
                    WhatId = opp.Id,
                    OwnerId = opp.OwnerId,
                    Subject = 'Kickoff call with ' + primary.Name,
                    ActivityDate = Date.today().addDays(7)
                ));
            }
        }
        if (!tasks.isEmpty()) {
            Database.insert(tasks, AccessLevel.USER_MODE);
        }
    }
}

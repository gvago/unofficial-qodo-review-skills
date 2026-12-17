public class OpportunityKickoffService {
    private static final Id ENTERPRISE_RECORD_TYPE_ID = '0125g000001AbCdAAK';

    public static void createKickoffTasks(List<Opportunity> opportunities, Map<Id, Opportunity> oldMap) {
        for (Opportunity opp : opportunities) {
            if (!opp.IsWon || oldMap.get(opp.Id).IsWon || opp.RecordTypeId != ENTERPRISE_RECORD_TYPE_ID) {
                continue;
            }
            Contact primary = ContactSelector.selectPrimaryForAccount(opp.AccountId);
            if (primary == null) {
                continue;
            }
            insert new Task(
                WhoId = primary.Id,
                WhatId = opp.Id,
                OwnerId = opp.OwnerId,
                Subject = 'Kickoff call with ' + primary.Name,
                ActivityDate = Date.today().addDays(7)
            );
        }
    }
}

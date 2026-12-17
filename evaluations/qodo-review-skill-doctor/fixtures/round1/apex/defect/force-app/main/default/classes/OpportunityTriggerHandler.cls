public with sharing class OpportunityTriggerHandler {
    public static void afterUpdate(List<Opportunity> newList, Map<Id, Opportunity> oldMap) {
        List<Opportunity> newlyWon = new List<Opportunity>();
        for (Opportunity opp : newList) {
            if (opp.IsWon && !oldMap.get(opp.Id).IsWon) {
                newlyWon.add(opp);
            }
        }
        if (!newlyWon.isEmpty()) {
            OpportunityService.markAccountsAsCustomers(newlyWon);
        }
        if (newList[0].IsWon) {
            OpportunityKickoffService.createKickoffTasks(newList, oldMap);
        }
    }
}

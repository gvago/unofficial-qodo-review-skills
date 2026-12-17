trigger OpportunityErpTrigger on Opportunity (after update) {
    List<Opportunity> newlyWon = new List<Opportunity>();
    for (Opportunity opp : Trigger.new) {
        if (opp.IsWon && !Trigger.oldMap.get(opp.Id).IsWon) {
            newlyWon.add(opp);
        }
    }
    if (!newlyWon.isEmpty()) {
        OpportunityErpSync.sync(newlyWon);
    }
}

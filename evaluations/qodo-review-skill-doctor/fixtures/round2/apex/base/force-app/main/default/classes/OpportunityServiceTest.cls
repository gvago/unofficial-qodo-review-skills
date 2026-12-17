@isTest
private class OpportunityServiceTest {
    @isTest
    static void stampsCustomerSinceOnFirstWin() {
        Account acc = new Account(Name = 'Acme');
        insert acc;
        Opportunity opp = new Opportunity(
            Name = 'Acme renewal',
            AccountId = acc.Id,
            StageName = 'Prospecting',
            CloseDate = Date.today().addDays(30)
        );
        insert opp;

        Test.startTest();
        opp.StageName = 'Closed Won';
        update opp;
        Test.stopTest();

        Account reloaded = [SELECT Customer_Since__c FROM Account WHERE Id = :acc.Id];
        Assert.areEqual(Date.today(), reloaded.Customer_Since__c);
    }
}

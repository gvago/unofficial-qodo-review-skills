@isTest
private class OpportunityErpSyncTest {
    @isTest
    static void publishesOnlyWonOpportunitiesWithAccountNumbers() {
        List<Account> accounts = new List<Account>();
        for (String accountNumber : new List<String>{ '', 'ACME-100' }) {
            Account acc = new Account(Name = 'Account ' + accountNumber, AccountNumber = accountNumber);
            insert acc;
            accounts.add(acc);
        }
        List<Opportunity> opps = new List<Opportunity>();
        for (Account acc : accounts) {
            opps.add(new Opportunity(
                Name = acc.Name,
                AccountId = acc.Id,
                StageName = 'Closed Won',
                CloseDate = Date.today()
            ));
        }
        insert opps;

        Test.startTest();
        OpportunityErpSync.sync(opps);
        Assert.areEqual(1, Limits.getQueueableJobs());
        Test.stopTest();
    }
}
